"""Ассистент комплекса (issue #21): команды + LLM + журнал операций.

Слои (как в RoketBot: handlers.py + chat_parser.py + ai_parser.py):
1. Навигационные команды прототипа dasboard_ts («открой статистику», «пары»,
   «сводка по базе») — обрабатываются первыми и возвращают действие navigate;
2. детерминированный маршрутизатор chat_parser.parse (порт RoketBot) —
   спецификации / интервалы / статистика / протоколы / ТЧХ;
3. фолбэк ai_parser.parse — свободные формулировки через LLM
   (OpenAI-совместимый API, порт RoketBot ai_parser.py + llm_client.py).

Каждая команда и ошибка попадают в журнал операций сессии (ops-log, в памяти
процесса, как manager.append_log в RoketBot) с логином пользователя —
его читает ConsoleDrawer через GET /api/assistant/ops-log.
"""

from __future__ import annotations

import logging
import math
import re
import statistics
from collections import deque
from datetime import datetime

from sqlalchemy.orm import Session

from ..config import SETTINGS
from ..models import Psidata, PsidataTemp, Specification, TemperatureProfile
from . import ai_parser, chat_parser, math_engine, protocol_service, spec_service
from .measurement_service import PARAM_COLUMNS, PARAM_UNITS

log = logging.getLogger("dashboard.assistant")

# Модули навигации (ModuleId фронтенда) — команды прототипа AssistantDrawer.
# Порядок: (ключевые слова, модуль, ответ)
_NAVIGATE_RULES: list[tuple[tuple[str, ...], str, str]] = [
    (("стат", "dashboard", "дашборд"), "dashboard", "Открываю модуль «Статистика — DashBoard»."),
    (("график", "тчх", "монотонно"), "graph", "Открываю модуль «Графики резонаторов» (ТЧХ, полином и монотонность)."),
    (("архив",), "archive", "Открываю модуль «Архив БД» с каскадным фильтром."),
    (("протокол",), "protocols", "Открываю модуль «Протоколы»."),
    (("спец",), "spec_editor", "Открываю «Редактор спецификаций»."),
    (("пар",), "pairs", "Открываю утилиту «Формирование пар резонаторов»."),
    (("ч3", "частотомер"), "freq_measure", "Открываю установку «Измерение частоты Ч3-85/6»."),
    (("стенд", " рт", "рт-"), "rt_stand", "Открываю «Стенд измерения параметров РТ»."),
    (("виртуал",), "virtual_measure", "Открываю «Виртуальный замер»."),
    (("темп",), "temp_profiles", "Открываю «Температурные таблицы ПСИ»."),
    (("справ", "документ"), "documentation", "Открываю встроенную «Документацию»."),
]

# Явные команды перехода: «открой статистику», «перейди в архив»
_NAV_VERBS_RE = re.compile(r"\b(открой\w*|перейд\w*|перейти\w*|запуст\w*|включ\w*|вкладк\w*)\b", re.I)

HELP_TEXT = """Команды ассистента:
• «открой статистику / графики / архив / протоколы / спецификации / пары / ч3-85/6 / стенд РТ / виртуальный замер / справка»
• «сводка по базе»
• «список спецификаций [текст]» · «спецификация РК507-98.415М-220»
• «интервалы <спецификация>» · «список профилей»
• «статистика мск 456 [FL]» · «статистика JN4450-JN4455» · «статистика тип РК450 за 2024»
• «протоколы мск 456» · «протокол ID 42» · «протокол pdf ID 42»
• «тчх JN4450» / «график JN4450»
Свободные формулировки понимает LLM (если настроен LLM_*)."""

# Журнал операций сессии (в памяти процесса, как manager.append_log RoketBot)
_OPS_LOG: deque[dict] = deque(maxlen=300)
_op_seq = 0


def append_op(user: str, module: str, message: str, level: str = "info") -> dict:
    """Записать операцию в журнал сессии (логин пользователя обязателен)."""
    global _op_seq
    _op_seq += 1
    entry = {
        "id": _op_seq,
        "time": datetime.now().strftime("%H:%M:%S"),
        "user": user or "unknown",
        "module": module,
        "level": level,
        "message": message,
    }
    _OPS_LOG.append(entry)
    return entry


def get_ops_log(limit: int = 200) -> list[dict]:
    """Последние операции журнала (новые в конце)."""
    items = list(_OPS_LOG)
    return items[-max(1, min(int(limit), 300)):]


def clear_ops_log() -> int:
    """Очистить журнал операций."""
    cleared = len(_OPS_LOG)
    _OPS_LOG.clear()
    return cleared


# ===========================================================================
# Обработка сообщения
# ===========================================================================

def handle_message(session: Session, text: str, user: str = "") -> dict:
    """Обработать сообщение ассистенту.

    Порядок: явная навигация («открой …») → детерминированный chat_parser →
    короткие навигационные команды прототипа → фолбэк LLM → «не распознано».
    """
    user = user or "unknown"
    text = (text or "").strip()
    if not text:
        return {"reply": "Введите команду. «помощь» — список команд.", "intent": None, "source": "empty"}

    # 1) Явная команда перехода: «открой статистику»
    nav = _navigate_explicit(text, session)
    if nav is not None:
        append_op(user, "Assistant", f"Команда «{text}» → переход в «{nav['navigate']}»", "success")
        return nav

    # 2) Детерминированный разбор (порт chat_parser.py)
    parsed = chat_parser.parse(text)
    if parsed is not None and not _is_dead_end(parsed):
        result = _dispatch(session, parsed, user, text)
        append_op(user, "Assistant", f"Команда «{text}» → {result.get('intent')}", "success")
        return result

    # 3) Короткие навигационные команды прототипа («графики», «пары», «сводка по базе»)
    nav = _navigate_bare(text, session)
    if nav is not None:
        append_op(user, "Assistant", f"Команда «{text}» → {nav.get('intent', 'переход')}", "success")
        return nav

    # 4) Фолбэк LLM (порт ai_parser.py; без сервера — недоступен)
    if SETTINGS.llm_enabled:
        parsed = ai_parser.parse(text)
        if parsed is not None and not _is_dead_end(parsed):
            result = _dispatch(session, parsed, user, text)
            result["source"] = "llm"
            append_op(user, "Assistant", f"Команда «{text}» → {result.get('intent')} (LLM)", "success")
            return result

    reply = (
        "Команда не распознана. Попробуйте: «открой графики», «открой архив», "
        "«спецификации», «подбор пар», «сводка по базе», «статистика мск …», «помощь»."
    )
    append_op(user, "Assistant", f"Команда «{text}» не распознана", "warn")
    return {"reply": reply, "intent": None, "source": "unknown"}


def _is_dead_end(parsed: dict) -> bool:
    """Разбор без данных: «статистика» без МСК/номеров/типа — передаём навигации."""
    if parsed.get("intent") == "stat":
        p = parsed.get("params") or {}
        return not any(
            p.get(k) for k in ("msk", "msks", "numbers", "measure_id", "spc", "rtype")
        )
    return False


def _navigate_explicit(text: str, session: Session) -> dict | None:
    """«открой статистику» / «перейди в архив» — модуль по ключевому слову."""
    if _NAV_VERBS_RE.search(text) is None:
        return None
    return _module_for(text, session)


def _navigate_bare(text: str, session: Session) -> dict | None:
    """Короткие команды прототипа: «графики», «пары», «сводка по базе»."""
    if len(text.split()) > 4:
        return None  # длинные фразы — не навигация (даже со словом «годных»)
    q = f" {text.lower()} "
    # «сводка по базе» — как в прототипе AssistantDrawer
    if any(k in q for k in ("сводк", "баз", "годн")):
        return _summary(session)
    return _module_for(text, session)


def _module_for(text: str, session: Session) -> dict | None:
    """Модуль по ключевому слову (порт локального разборщика AssistantDrawer)."""
    q = f" {text.lower()} "
    for keys, module, reply in _NAVIGATE_RULES:
        if not any(k in q for k in keys):
            continue
        if module == "spec_editor":
            active = session.query(Specification).filter(Specification.deleted.is_(False)).count()
            reply += f" Активных спецификаций: {active}."
        return {"reply": reply, "intent": "navigate", "source": "navigation", "navigate": module}
    return None


def _summary(session: Session) -> dict:
    """«сводка по базе»: записи, МСК, спецификации, годные (порт прототипа)."""
    total = session.query(Psidata).count()
    distinct_msk = [r[0] for r in session.query(Psidata.msk).distinct().all() if r[0]]
    specs = session.query(Specification).filter(Specification.deleted.is_(False)).count()
    pass_rows = session.query(Psidata).filter(Psidata.status == "Годен").count()
    pct = (pass_rows / total * 100) if total else 0.0
    reply = (
        f"Сводка по базе: записей {total}, партий МСК {len(distinct_msk)}, "
        f"спецификаций {specs}. Годных: {pass_rows} ({pct:.1f}%)."
    )
    return {"reply": reply, "intent": "summary", "source": "navigation"}


def _dispatch(session: Session, parsed: dict, user: str, text: str = "") -> dict:
    intent = parsed.get("intent")
    params = parsed.get("params") or {}
    try:
        handler = {
            "help": _do_help,
            "spec_list": _do_spec_list,
            "spec_show": _do_spec_show,
            "intervals": _do_intervals,
            "interval_list": _do_interval_list,
            "protocol_search": _do_protocol_search,
            "protocol_info": _do_protocol_info,
            "protocol_pdf": _do_protocol_pdf,
            "tchx": _do_tchx,
            "stat": _do_stat,
        }.get(intent)
        if handler is None:
            return {"reply": f"Неизвестный интент {intent!r}", "intent": intent, "source": "parser"}
        return handler(session, params, user, text) if handler is _do_tchx else handler(session, params, user)
    except ValueError as exc:
        append_op(user, "Assistant", f"Ошибка команды «{intent}»: {exc}", "error")
        return {"reply": f"[Ошибка] {exc}", "intent": intent, "source": "parser"}
    except Exception as exc:  # noqa: BLE001 — ассистент отвечает текстом, не падает
        append_op(user, "Assistant", f"Сбой команды «{intent}»: {exc}", "error")
        return {"reply": f"[Сбой] Внутренняя ошибка: {exc}", "intent": intent, "source": "parser"}


# ===========================================================================
# Обработчики интентов
# ===========================================================================

def _do_help(session: Session, params: dict, user: str) -> dict:
    return {"reply": HELP_TEXT, "intent": "help", "source": "parser"}


def _do_spec_list(session: Session, params: dict, user: str) -> dict:
    search = params.get("search") or ""
    if search:
        # «спецификация Etalon» — единственное точное совпадение → карточка норм
        exact = spec_service.get_spec(session, search)
        if exact.get("ok") and exact.get("matched") in ("exact", "id"):
            return _do_spec_show(session, {"spc": search}, user)
    result = spec_service.list_specs(session, search=search, trash=False)
    specs = result["specs"]
    if not specs:
        return {"reply": f"Спецификации по запросу «{search}» не найдены.", "intent": "spec_list", "source": "parser"}
    lines = [f"Спецификации ({result['count']}):"]
    for s in specs[:15]:
        norm = s.get("norms", {}).get("Fr") or {}
        rng = ""
        if norm.get("use"):
            rng = f" · Fr {norm['min']}…{norm['max']} ppm"
        lines.append(f"• {s['name']} ({s['nameR']}, {s['nominal']}){rng}")
    if result["count"] > 15:
        lines.append(f"… и ещё {result['count'] - 15} — уточните поиск")
    return {"reply": "\n".join(lines), "intent": "spec_list", "source": "parser", "specs": specs}


def _do_spec_show(session: Session, params: dict, user: str) -> dict:
    spc = params.get("spc") or ""
    result = spec_service.get_spec(session, spc)
    if not result.get("ok"):
        return {"reply": result.get("error", "Спецификация не найдена"), "intent": "spec_show", "source": "parser"}
    spec = result["spec"]
    lines = [
        f"Спецификация «{spec['name']}» ({spec['nameR']}, {spec['nominal']}, ТУ {spec['tu']})",
        f"Профиль: {spec['profile']} · диапазон {spec['tMinLimit']}…{spec['tMaxLimit']} °C · полином {spec['polyDegree']}",
        "Нормы:",
    ]
    for p, n in spec["norms"].items():
        use = "✓" if n.get("use") else "—"
        lo = "−∞" if n.get("min") is None else f"{n['min']:g}"
        hi = "+∞" if n.get("max") is None else f"{n['max']:g}"
        lines.append(f"  {use} {p}: {lo} … {hi} {PARAM_UNITS.get(p, '')}".rstrip())
    if spec.get("rtParams"):
        rt = spec["rtParams"]
        lines.append(
            f"РТ: Imax {rt.get('iMax')} мА · Iуст {rt.get('iUst')} мА · "
            f"Uуст1 {rt.get('uUst1')} В · ΔF(10 мин) {rt.get('dfTime1Ppm')} ppm"
        )
    reply = "\n".join(lines)
    if params.get("pdf"):
        reply += "\nPDF-версию таблицы норм можно распечатать из карточки спецификации в модуле «Спецификации»."
    return {"reply": reply, "intent": "spec_show", "source": "parser", "spec": spec}


def _do_interval_list(session: Session, params: dict, user: str) -> dict:
    search = (params.get("search") or "").strip().lower()
    profiles = session.query(TemperatureProfile).order_by(TemperatureProfile.id).all()
    lines = []
    for p in profiles:
        if search and search not in (p.name or "").lower() and search not in (p.interval_name or "").lower():
            continue
        points = (p.temperatures or "").split()
        rng = f"{points[0]}…{points[-1]} °C" if points else "—"
        lines.append(f"• {p.name}: {rng} ({len(points)} точек) — {p.interval_name or 'без описания'}")
    if not lines:
        return {"reply": "Температурные профили не найдены.", "intent": "interval_list", "source": "parser"}
    head = f"Температурные профили ({len(lines)}):" if not search else f"Профили по запросу «{params.get('search')}»:"
    return {"reply": head + "\n" + "\n".join(lines), "intent": "interval_list", "source": "parser"}


def _do_intervals(session: Session, params: dict, user: str) -> dict:
    profile_name = params.get("profile")
    spec_name = params.get("spc")
    profile = None
    spec = None
    if profile_name:
        profile = _find_profile(session, profile_name)
        if profile is None:
            # «интервалы РК-320-РТ-10М» — имя совпало со спецификацией,
            # а не с профилем: берём профиль спецификации
            resolved = spec_service.get_spec(session, profile_name)
            if resolved.get("ok"):
                spec = resolved["spec"]
                profile = _find_profile(session, spec.get("profile") or "")
            if profile is None:
                raise ValueError(f"Профиль {profile_name!r} не найден. Список: «список профилей»")
    elif spec_name:
        resolved = spec_service.get_spec(session, spec_name)
        if not resolved.get("ok"):
            raise ValueError(resolved.get("error", "Спецификация не найдена"))
        spec = resolved["spec"]
        profile = _find_profile(session, spec.get("profile") or "")
        if profile is None:
            raise ValueError(f"У спецификации «{spec['name']}» не задан температурный профиль")
    if profile is None:
        return _do_interval_list(session, {}, user)

    points = [float(t) for t in (profile.temperatures or "").split()]
    step = points[1] - points[0] if len(points) > 1 else 0.0
    reply = (
        f"Профиль «{profile.name}»:\n"
        f"Диапазон {points[0]:g}…{points[-1]:g} °C, шаг {step:g} °C, точек {len(points)}.\n"
        f"Точки: {' '.join(f'{t:g}' for t in points)}\n"
        f"Описание: {profile.interval_name or '—'}"
    )
    return {"reply": reply, "intent": "intervals", "source": "parser"}


def _find_profile(session: Session, name: str):
    """Профиль по имени (точное → без учёта регистра/пробелов)."""
    name = (name or "").strip()
    if not name:
        return None
    row = session.query(TemperatureProfile).filter(TemperatureProfile.name == name).first()
    if row is not None:
        return row
    compact = name.replace(" ", "").lower()
    for p in session.query(TemperatureProfile).all():
        if (p.name or "").replace(" ", "").lower() == compact:
            return p
    return None


def _do_protocol_search(session: Session, params: dict, user: str) -> dict:
    msk = params.get("msk")
    numbers = params.get("numbers")
    if not msk and not numbers:
        return {"reply": "Укажите МСК и/или номера резонаторов: «протоколы мск 456».", "intent": "protocol_search", "source": "parser"}
    result = protocol_service.list_protocols(session, msk=msk, numbers=numbers, psi_type=params.get("psi_type"))
    protocols = result["protocols"]
    if not protocols:
        return {"reply": "Сохранённые протоколы по запросу не найдены. Создайте протокол в модуле «Протоколы».", "intent": "protocol_search", "source": "parser"}
    lines = [f"Протоколы ({result['count']}):"]
    for p in protocols[:10]:
        lines.append(
            f"• №{p['protokolN']} ({p['psiType']}) · {p['date']} · МСК {p['msk']} · {p['spc']} · "
            f"позиций {p['countItems']} · ID {p['id']} · PDF: {p['pdfUrl']}"
        )
    return {"reply": "\n".join(lines), "intent": "protocol_search", "source": "parser", "protocols": protocols}


def _do_protocol_info(session: Session, params: dict, user: str) -> dict:
    pid = params.get("protokol_id")
    if pid is None:
        raise ValueError("Не указан ID протокола: «протокол ID 42»")
    try:
        data = protocol_service.get_protocol(session, int(pid))
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    reply = (
        f"Протокол №{data['protokolN']} (ID {data['id']}, {data['psiType']}):\n"
        f"МСК {data['msk']} · спецификация {data['spc']} · замер {data['measureId']} · {data['date']}\n"
        f"Позиций: {data['count']} · Заказчик: {data['customer'] or '—'}\n"
        f"PDF: /api/protocols/{data['id']}/pdf"
    )
    return {"reply": reply, "intent": "protocol_info", "source": "parser"}


def _do_protocol_pdf(session: Session, params: dict, user: str) -> dict:
    pid = params.get("protokol_id")
    if pid is None:
        return _do_protocol_search(session, params, user)
    try:
        protocol_service.get_protocol(session, int(pid))
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    url = f"/api/protocols/{int(pid)}/pdf"
    return {
        "reply": f"PDF протокола ID {pid}: откройте ссылку в модуле «Протоколы» или скачайте: {url}",
        "intent": "protocol_pdf",
        "source": "parser",
        "protocolPdfUrl": url,
    }


def _do_tchx(session: Session, params: dict, user: str, text: str = "") -> dict:
    numbers = params.get("numbers") or []
    if not numbers:
        raise ValueError("Укажите номер резонатора: «тчх JN4450»")
    q = session.query(Psidata).filter(Psidata.n.in_([str(n).strip().upper() for n in numbers]))
    rows = q.order_by(Psidata.measure_id).all()
    if not rows and text:
        # фолбэк веб-версии: номера с дефисами внутри («тчх 826-88-001») —
        # archive_service.parse_numbers_input понимает префиксы с дефисами
        from .archive_service import parse_numbers_input as parse_archive_numbers

        cleaned = re.sub(r"\b(?:тчх|tchx|график\w*|замер\w*|покажи|показать|номер\w*)\b", " ", text, flags=re.I)
        want = {n.strip().upper() for n in (parse_archive_numbers(cleaned) or []) if n}
        if want:
            rows = (
                session.query(Psidata)
                .filter(Psidata.n.in_(want))
                .order_by(Psidata.measure_id)
                .all()
            )
    if not rows:
        # фолбэк: поиск без учёта регистра/пробелов
        all_rows = session.query(Psidata).all()
        want = {str(n).strip().upper().replace(" ", "") for n in numbers}
        rows = [r for r in all_rows if (r.n or "").strip().upper().replace(" ", "") in want]
    if not rows:
        raise ValueError(f"Резонаторы {', '.join(numbers)} в базе не найдены")

    lines = [f"Замеры ТЧХ ({len(rows)}):"]
    curves_payload = []
    for row in rows[:5]:
        # кривая F(T) из psidatatemp
        temps = (
            session.query(PsidataTemp)
            .filter(PsidataTemp.measure_id == row.measure_id, PsidataTemp.n == row.n)
            .order_by(PsidataTemp.temp)
            .all()
        )
        curve = [[float(t.temp), float(t.f)] for t in temps]
        if curve:
            xs = [p[0] for p in curve]
            ys = [p[1] for p in curve]
            mono = math_engine.monotonicity(xs, ys, xs[0], xs[-1], 3)
            jm = math_engine.jumps(xs, ys, xs[0], xs[-1], 3)
            lines.append(
                f"• {row.n} (МСК {row.msk}, {row.spc}): точек {len(curve)}, "
                f"Mono {mono.delta:.3f} ppm (T={mono.t_at_max}), "
                f"Jump+ {jm.jump_plus:.3f} / Jump− {jm.jump_minus:.3f}, "
                f"Fr {row.f:g} ppm, R {row.r:g} Ом, статус {row.status}"
            )
            curves_payload.append({"id": row.id, "n": row.n, "points": curve})
        else:
            lines.append(
                f"• {row.n} (МСК {row.msk}, {row.spc}): кривой ТЧХ нет, "
                f"Fr {row.f:g} ppm, R {row.r:g} Ом, статус {row.status}"
            )
    lines.append("Полный анализ кривых — модуль «Графики резонаторов».")
    return {"reply": "\n".join(lines), "intent": "tchx", "source": "parser", "curves": curves_payload}


# ===========================================================================
# Статистика (порт RoketBot/stats_service.py под SQLAlchemy-модели)
# ===========================================================================

# Параметр → атрибут Psidata (расширение PARAM_COLUMNS метриками ТЧХ)
_STAT_FIELD_COLUMNS: dict[str, str] = dict(PARAM_COLUMNS)
_STAT_FIELD_COLUMNS.update(
    {
        "Tmax": "extr_1",
        "Tmin": "extr_2",
        "Fmax": "fmax",
        "Fmin": "fmin",
        "Fptp": "fptp",
        "TurnOver": "turn_over",
        "Rb": "rb",
        "Cq": "cq",
    }
)
_DEFAULT_FIELDS = ("Fr", "R")
_MAX_ROWS = 2000
_TEMP_EXTREMUM_FIELDS = {"Tmax", "Tmin"}
_TEMP_EXTREMUM_MIN = -60.0
_TEMP_EXTREMUM_MAX = 150.0


def _parse_db_date(value: str) -> datetime | None:
    """Дата psidata («19.11.2026» или ISO) → datetime."""
    s = (value or "").strip()[:10]
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _resolve_msks(session: Session, msks: list[str]) -> list[str]:
    """МСК как в psidata: точное совпадение → варианты с «*» → подстрока."""
    known = [r[0] for r in session.query(Psidata.msk).distinct().all() if r[0]]
    out: list[str] = []
    for m in msks:
        if m in known:
            out.append(m)
            continue
        compact = m.replace("*", "")
        candidates = [k for k in known if k.replace("*", "").startswith(compact) or compact in k]
        if len(candidates) == 1:
            out.append(candidates[0])
        elif candidates:
            raise ValueError(f"МСК {m!r} неоднозначен: {', '.join(candidates[:5])}")
        else:
            close = [k for k in known if m[:4] in k] or known[:5]
            raise ValueError(
                f"В базе нет записей для МСК {m!r}. Похожие: {', '.join(close[:5])}"
            )
    return out


def _fetch_stat_rows(
    session: Session,
    msk: str | None,
    msks: list[str] | None,
    numbers: list[str] | None,
    measure_id: int | None,
    spc: str | None,
    rtype: str | None,
    date_from: str | None,
    date_to: str | None,
) -> list[Psidata]:
    """Выборка psidata по фильтрам (порт _fetch_rows RoketBot)."""
    q = session.query(Psidata)
    if msks:
        q = q.filter(Psidata.msk.in_(_resolve_msks(session, msks)))
    elif msk:
        q = q.filter(Psidata.msk.in_(_resolve_msks(session, [msk])))
    if measure_id is not None:
        q = q.filter(Psidata.measure_id == int(measure_id))
    if numbers:
        q = q.filter(Psidata.n.in_([str(n).strip().upper() for n in numbers]))
    if spc:
        resolved = spec_service.get_spec(session, spc)
        if resolved.get("ok"):
            q = q.filter(Psidata.spc == resolved["spec"]["name"])
        else:
            q = q.filter(Psidata.spc == spc)
    if rtype:
        type_compact = rtype.replace(" ", "").lower()
        spc_names = [
            r.name
            for r in session.query(Specification).all()
            if (r.name_r or "").replace(" ", "").lower().startswith(type_compact[:6])
        ]
        if not spc_names:
            raise ValueError(f"Спецификаций типа {rtype!r} не найдено")
        q = q.filter(Psidata.spc.in_(spc_names))
    rows = q.limit(_MAX_ROWS).all()

    # период (Date — строка «dd.mm.YYYY»)
    if date_from or date_to:
        lo = datetime.strptime(date_from, "%Y-%m-%d") if date_from else None
        hi = datetime.strptime(date_to, "%Y-%m-%d") if date_to else None
        if hi is not None:
            from datetime import timedelta

            hi = hi + timedelta(days=1)
        rows = [
            r for r in rows
            if (d := _parse_db_date(r.date)) is not None
            and (lo is None or d >= lo)
            and (hi is None or d < hi)
        ]
    return rows


def _param_stats(values: list[float], vmin: float | None, vmax: float | None) -> dict:
    """Статистика одного параметра (порт _param_stats RoketBot + IQR)."""
    n = len(values)
    res: dict = {
        "n": n,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
        "mean": statistics.fmean(values) if values else None,
        "median": statistics.median(values) if values else None,
        "stdev": statistics.stdev(values) if n > 1 else None,
        "outliers": [],
        "outNorm": 0,
    }
    if vmin is not None:
        res["outNorm"] += sum(1 for v in values if v < float(vmin))
    if vmax is not None:
        res["outNorm"] += sum(1 for v in values if v > float(vmax))
    if n >= 4:
        try:
            q1, _q2, q3 = statistics.quantiles(values, n=4)
            if q3 > q1:
                iqr = q3 - q1
                lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                res["outliers"] = [v for v in values if v < lo or v > hi]
        except statistics.StatisticsError:
            pass
    return res


def _stat_section(rows: list[Psidata], fields: list[str]) -> dict:
    """Секция статистики одной группы (одна спецификация) — заготовка для UI-таблиц."""
    return {"spc": rows[0].spc, "rows": rows, "fields": fields}


def _do_stat(session: Session, params: dict, user: str) -> dict:
    """Интент stat: выборка → секции по спецификации → статистика параметров."""
    msk = params.get("msk")
    msks = params.get("msks")
    numbers = params.get("numbers")
    measure_id = params.get("measure_id")
    spc = params.get("spc")
    rtype = params.get("rtype")
    date_from = params.get("date_from")
    date_to = params.get("date_to")
    fields = [f for f in (params.get("fields") or []) if f and f != "*"] or list(_DEFAULT_FIELDS)
    all_mode = bool(params.get("fields") and "*" in params["fields"])
    mode = params.get("mode")

    if not msks and not msk and not numbers and not measure_id and not spc and not rtype:
        return {
            "reply": (
                "Нужны МСК, номера резонаторов, ID замера, спецификация или тип: "
                "«статистика мск 456», «статистика JN4450-JN4455», «статистика тип РК450 за 2024»"
            ),
            "intent": "stat",
            "source": "parser",
        }

    # нормализация полей
    resolved_fields: list[str] = []
    for f in fields:
        col = _STAT_FIELD_COLUMNS.get(f)
        if col is None:
            known = ", ".join(sorted(_STAT_FIELD_COLUMNS))
            raise ValueError(f"Параметр {f!r} не поддерживается. Доступны: {known}")
        if f not in resolved_fields:
            resolved_fields.append(f)
    if all_mode:
        resolved_fields = [f for f in _STAT_FIELD_COLUMNS if f in PARAM_COLUMNS]

    rows = _fetch_stat_rows(session, msk, msks, numbers, measure_id, spc, rtype, date_from, date_to)
    if not rows:
        return {"reply": "По заданным условиям записей в базе нет.", "intent": "stat", "source": "parser"}

    # группировка: combined — по спецификации; split — по (МСК, спецификация)
    multi_msk = bool(msks and len(msks) > 1)
    grouped: dict[tuple, list[Psidata]] = {}
    for r in rows:
        key = (r.msk or "", r.spc or "") if multi_msk and mode == "split" else ("", r.spc or "")
        grouped.setdefault(key, []).append(r)

    lines = ["Статистика измерений (ПСИ):"]
    head = []
    if msks and len(msks) > 1:
        head.append("МСК: " + ", ".join(msks))
    elif msk:
        head.append(f"МСК: {msk}")
    if rtype:
        head.append(f"тип: {rtype}")
    if date_from or date_to:
        head.append(f"период: {date_from or '…'} — {date_to or 'наст.'}")
    if head:
        lines.append(" · ".join(head))
    lines.append(f"Записей всего: {len(rows)}")

    for (msk_key, spc_name), group in list(grouped.items())[:10]:
        spec = session.query(Specification).filter(Specification.name == spc_name).first()
        norms = spec.norms_dict() if spec else {}
        good = sum(1 for r in group if (r.status or "") == "Годен")
        sub = [f"Спецификация: {spc_name or '—'}"]
        if msk_key:
            sub.append(f"МСК: {msk_key}")
        sub.append(f"записей {len(group)} (годных {good}, брак {len(group) - good})")
        lines.append("")
        lines.append(" · ".join(sub))

        for field in resolved_fields:
            col = _STAT_FIELD_COLUMNS[field]
            values: list[float] = []
            for r in group:
                v = getattr(r, col)
                if v is None:
                    continue
                v = float(v)
                if not math.isfinite(v):
                    continue
                if field in _TEMP_EXTREMUM_FIELDS and not (_TEMP_EXTREMUM_MIN <= v <= _TEMP_EXTREMUM_MAX):
                    continue  # служебные значения экстремумов
                values.append(v)
            if not values:
                lines.append(f"  {field}: нет корректных значений")
                continue
            norm = norms.get(field) or {}
            vmin = norm.get("min") if norm.get("use") else None
            vmax = norm.get("max") if norm.get("use") else None
            st = _param_stats(values, vmin, vmax)
            rng = ""
            if vmin is not None or vmax is not None:
                lo = "−∞" if vmin is None else f"{vmin:g}"
                hi = "+∞" if vmax is None else f"{vmax:g}"
                rng = f" (норма {lo}…{hi} {PARAM_UNITS.get(field, '')})".rstrip()
            outliers = ", ".join(f"{v:g}" for v in st["outliers"][:6])
            if len(st["outliers"]) > 6:
                outliers += f" (+{len(st['outliers']) - 6})"
            lines.append(
                f"  {field}{rng}: N={st['n']} · мин {st['min']:g} · макс {st['max']:g} · "
                f"среднее {st['mean']:.3f} · медиана {st['median']:g} · СКО {st['stdev']:.3f}"
                + (f" · вне норм {st['outNorm']}" if vmin is not None or vmax is not None else "")
                + (f" · выбросы IQR: {outliers}" if st["outliers"] else " · выбросы IQR: нет")
            )

    lines.append("")
    lines.append("Выбросы — по IQR (1.5×), вне норм — по Min/Max спецификации. Без параметра считаются Fr и R.")
    reply = "\n".join(lines)
    if params.get("pdf"):
        reply += "\nPDF-отчёт статистики выгружается из модуля «Статистика» (экспорт CSV) или протоколом ПСИ."
    return {"reply": reply, "intent": "stat", "source": "parser"}
