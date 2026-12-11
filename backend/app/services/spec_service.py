"""Сервис спецификаций.

Порты из DashBoard_New/SpecEditor (logic.py) и RoketBot:
- create_spec: имя обязательное и уникальное, клонирование из базовой строки
  (create_spec с base_from), журнал CREATE;
- save_spec: diff по колонкам "{col}: {old} -> {new}", журнал UPDATE;
- delete_spec: мягкое удаление — снимок строки JSON в `specification_trash`
  (DeletedBy/DeletedAt) + флаг Deleted (restore в DashBoard_New не был
  реализован, здесь добавлен), журнал DELETE/RESTORE;
- нормализация имён: spec_resolver.resolve_spec_name (порт RoketBot/spec_resolver.py).

Норма «не задана» в DashBoard_New кодируется строкой "no"; в веб-версии это NULL.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import NORM_PARAMS, Specification, SpecLog, SpecTrash
from . import spec_resolver

log = logging.getLogger("dashboard.specs")

_SEP_RE = re.compile(r"[\-\s]")


def _compact(name: str) -> set[str]:
    """Ключи имени без разделителей (для поиска «рк409» в «РК-409-20М-А»)."""
    base = _SEP_RE.sub("", spec_resolver._clean(name))
    if not base:
        return set()
    return {base, base.translate(spec_resolver._TRANSLIT)}

# API-поле → (атрибут модели, человекочитаемая подпись для журнала)
_FIELD_MAP: list[tuple[str, str, str]] = [
    ("nameR", "name_r", "Тип резонатора"),
    ("spcCode", "spc_code", "Код спецификации"),
    ("nominal", "nominal", "Номинал"),
    ("nominalHz", "nominal_hz", "Номинал, Гц"),
    ("profile", "profile", "Профиль"),
    ("loadType", "load_type", "Тип измерения"),
    ("loadValuePf", "load_value", "Ёмкость, пФ"),
    ("tu", "tu", "ТУ"),
    ("corpus", "korpus", "Корпус"),
    ("powerUw", "power", "Мощность, uW"),
    ("garmonica", "garmonica", "Гармоника"),
    ("tNastr", "tnastr", "Опорная T, °C"),
    ("tMinLimit", "t_min_limit", "T мин, °C"),
    ("tMaxLimit", "t_max_limit", "T макс, °C"),
    ("polyDegree", "poly_degree", "Степень полинома"),
    ("bdSave", "bd_save", "Вносить измерения в БД"),
    ("printProtocol", "print_protocol", "Печать протокола ПСИ"),
    ("printGraph", "print_graph", "Печать графиков ТЧХ"),
    ("anomalFilter", "anomal_filter", "Отбраковка аномальных точек"),
    ("spurUse", "spur_use", "Контроль Spur"),
    ("spurMaxDb", "spur_max_db", "Порог Spur, дБ"),
    ("imax", "imax", "Imax"),
    ("iust", "iust", "Iуст"),
    ("uust1", "uust_1", "Uуст1"),
    ("dfTime1Ppm", "df_time_1", "dfTime1Ppm"),
]

_RT_PARAMS = {"iMax": "imax", "iUst": "iust", "uUst1": "uust_1", "dfTime1Ppm": "df_time_1"}


# ---------------------------------------------------------------------------
# Сериализация
# ---------------------------------------------------------------------------

def _norm_attr(param: str) -> str:
    return "rcrb" if param == "RcRb" else param.lower()


def spec_to_api(spec: Specification) -> dict:
    """ORM-модель → JSON (совпадает с интерфейсом Specification фронтенда)."""
    return {
        "id": spec.id,
        "name": spec.name,
        "nameR": spec.name_r,
        "spcCode": spec.spc_code,
        "nominal": spec.nominal,
        "nominalHz": spec.nominal_hz,
        "profile": spec.profile,
        "loadType": spec.load_type,
        "loadValuePf": spec.load_value,
        "tu": spec.tu,
        "corpus": spec.korpus,
        "powerUw": spec.power,
        "garmonica": spec.garmonica,
        "tNastr": spec.tnastr,
        "tMinLimit": spec.t_min_limit,
        "tMaxLimit": spec.t_max_limit,
        "polyDegree": spec.poly_degree,
        "norms": spec.norms_dict(),
        "bdSave": bool(spec.bd_save),
        "printProtocol": bool(spec.print_protocol),
        "printGraph": bool(spec.print_graph),
        "anomalFilter": bool(spec.anomal_filter),
        "spurUse": bool(spec.spur_use),
        "spurMaxDb": spec.spur_max_db,
        "rtParams": _rt_to_api(spec),
        "deleted": bool(spec.deleted),
    }


def _rt_to_api(spec: Specification) -> dict | None:
    if spec.imax is None and spec.iust is None and spec.uust_1 is None and spec.df_time_1 is None:
        return None
    return {
        "iMax": spec.imax,
        "iUst": spec.iust,
        "uUst1": spec.uust_1,
        "dfTime1Ppm": spec.df_time_1,
    }


def _value_fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "вкл" if v else "выкл"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def _apply_spec_fields(spec: Specification, data: dict) -> None:
    """Применить поля API-запроса к ORM-модели (кроме Name/ID/Deleted)."""
    for api_field, attr, _label in _FIELD_MAP:
        if api_field in data:
            setattr(spec, attr, data[api_field])
    norms = data.get("norms")
    if norms:
        for p in NORM_PARAMS:
            n = norms.get(p) or {}
            attr = _norm_attr(p)
            spec.__setattr__(f"{attr}_use", bool(n.get("use", False)))
            spec.__setattr__(f"{attr}_min", _num_or_none(n.get("min")))
            spec.__setattr__(f"{attr}_max", _num_or_none(n.get("max")))
            spec.__setattr__(f"{attr}_code", n.get("code") or None)
    rt = data.get("rtParams")
    if rt is not None:
        for api_field, attr in _RT_PARAMS.items():
            if api_field in rt:
                setattr(spec, attr, _num_or_none(rt[api_field]))


def _num_or_none(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Журнал
# ---------------------------------------------------------------------------

def log_spec(session: Session, action: str, spec_name: str, changes: str, user_login: str) -> SpecLog:
    entry = SpecLog(action=action[:20], spec_name=spec_name[:255], changes=changes, user_login=user_login[:255])
    session.add(entry)
    return entry


def _log_date(entry: SpecLog) -> str:
    dt = entry.date_time or datetime.now()
    return dt.strftime("%d.%m.%Y %H:%M:%S")


def log_to_api(entry: SpecLog) -> dict:
    return {
        "id": entry.id,
        "action": entry.action,
        "specName": entry.spec_name,
        "changes": entry.changes,
        "userLogin": entry.user_login,
        "dateTime": _log_date(entry),
    }


# ---------------------------------------------------------------------------
# Поиск и чтение
# ---------------------------------------------------------------------------

def _all_names(session: Session, include_deleted: bool = True) -> list[str]:
    q = session.query(Specification.name)
    if not include_deleted:
        q = q.filter(Specification.deleted.is_(False))
    return [r[0] for r in q.all()]


def resolve_name(session: Session, name: str) -> dict:
    """Нормализация имени через порт spec_resolver (учитываются и удалённые)."""
    return spec_resolver.resolve_spec_name(name, _all_names(session))


def list_specs(session: Session, search: str = "", trash: bool = False, limit: int = 500) -> dict:
    """Список спецификаций с поиском по имени/типу/коду (в т.ч. по нормализованным ключам)."""
    q = session.query(Specification).filter(Specification.deleted.is_(trash))
    rows = q.order_by(Specification.name).all()
    rows = rows[: max(1, min(int(limit), 2000))]

    query = (search or "").strip()
    if query:
        q_keys = spec_resolver._keys(query)
        q_compact = _compact(query)
        low = query.casefold()
        rows = [
            r
            for r in rows
            if low in r.name.casefold()
            or low in (r.name_r or "").casefold()
            or low in (r.spc_code or "").casefold()
            or (spec_resolver._keys(r.name) & q_keys)
            # «рк409» находит «РК-409-20М-А»: разделители/регистр игнорируются
            or any(qc in nc or nc in qc for qc in q_compact for nc in _compact(r.name))
        ]
    return {"count": len(rows), "specs": [spec_to_api(r) for r in rows]}


def get_spec(session: Session, name: str) -> dict:
    """Получить спецификацию по имени (с нормализацией) или по ID."""
    row = _find_row(session, name)
    if row is None:
        return {"ok": False, "error": f"Спецификация {name!r} не найдена"}
    return {"ok": True, "spec": spec_to_api(row), "matched": "id" if str(name).isdigit() else "exact"}


def _find_row(session: Session, name_or_id: str | int) -> Specification | None:
    """Найти строку по ID (число) или по имени с нормализацией (порт spec_resolver)."""
    value = str(name_or_id)
    if value.isdigit():
        row = session.get(Specification, int(value))
        if row is not None:
            return row
    resolved = resolve_name(session, value)
    spc = resolved.get("spc")
    if not spc:
        return None
    return session.query(Specification).filter(Specification.name == spc).first()


# ---------------------------------------------------------------------------
# Создание / обновление / клонирование
# ---------------------------------------------------------------------------

def _normalized_collision(session: Session, new_name: str, exclude: str | None = None) -> str | None:
    """Существует ли другая спецификация с тем же именем без учёта разделителей/регистра."""
    new_keys = spec_resolver._keys(new_name)
    for n in _all_names(session):
        if exclude is not None and n == exclude:
            continue
        if spec_resolver._keys(n) & new_keys:
            return n
    return None


def create_spec(session: Session, data: dict, user_login: str, base_name: str | None = None) -> dict:
    """Создание спецификации (создать новую или скопировать из base_name).

    Порт SpecEditor create_spec: имя уникально; при base_from копируются все
    поля, кроме Name/ID; журнал: CREATE.
    """
    name = (data.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "Имя спецификации обязательно"}
    existing = session.query(Specification).filter(Specification.name == name).first()
    if existing is not None:
        return {"ok": False, "error": f"Спецификация {name!r} уже существует"}
    collision = _normalized_collision(session, name)
    if collision is not None:
        return {
            "ok": False,
            "error": f"Имя совпадает (без учёта разделителей/регистра) со спецификацией {collision!r}",
        }

    spec = Specification(name=name)
    base_row: Specification | None = None
    if base_name:
        base_row = session.query(Specification).filter(Specification.name == base_name).first()
        if base_row is None:
            return {"ok": False, "error": f"Базовая спецификация {base_name!r} не найдена"}
        _copy_row(base_row, spec)

    _apply_spec_fields(spec, data)
    session.add(spec)
    changes = (
        f"Создана спецификация {name!r} (копия {base_name!r})"
        if base_row is not None
        else f"Создана спецификация {name!r}"
    )
    log_spec(session, "CREATE", name, changes, user_login)
    session.commit()
    session.refresh(spec)
    return {"ok": True, "spec": spec_to_api(spec), "changes": changes}


def _copy_row(src: Specification, dst: Specification) -> None:
    """Копировать все поля, кроме ID/Name (порт create_spec с base_from)."""
    skip = {"id", "name", "deleted", "deleted_by", "deleted_at"}
    for attr in vars(src):
        if attr.startswith("_") or attr in skip:
            continue
        setattr(dst, attr, getattr(src, attr))


def update_spec(session: Session, name_or_id: str, data: dict, user_login: str) -> dict:
    """Обновление спецификации с diff-журналом (порт save_spec)."""
    row = _find_row(session, name_or_id)
    if row is None:
        return {"ok": False, "error": f"Спецификация {name_or_id!r} не найдена"}

    new_name = (data.get("name") or "").strip()
    if new_name and new_name != row.name:
        existing = session.query(Specification).filter(Specification.name == new_name).first()
        if existing is not None:
            return {"ok": False, "error": f"Спецификация {new_name!r} уже существует"}
        collision = _normalized_collision(session, new_name, exclude=row.name)
        if collision is not None:
            return {
                "ok": False,
                "error": f"Имя совпадает (без учёта разделителей/регистра) со спецификацией {collision!r}",
            }

    diffs: list[str] = []
    snapshot_before = spec_to_api(row)
    old_name = row.name

    _apply_spec_fields(row, data)
    if new_name and new_name != old_name:
        row.name = new_name
        diffs.append(f"Name: {old_name} -> {new_name}")

    after = spec_to_api(row)
    for api_field, _attr, label in _FIELD_MAP:
        old_v, new_v = snapshot_before.get(api_field), after.get(api_field)
        if old_v != new_v:
            diffs.append(f"{label}: {_value_fmt(old_v)} -> {_value_fmt(new_v)}")
    for p in NORM_PARAMS:
        old_n, new_n = snapshot_before["norms"].get(p) or {}, after["norms"].get(p) or {}
        if any(old_n.get(k) != new_n.get(k) for k in ("min", "max", "use", "code")):
            diffs.append(
                f"{p}: [{_value_fmt(new_n.get('min'))}..{_value_fmt(new_n.get('max'))}] "
                f"({_value_fmt(new_n.get('use'))})"
            )

    if diffs:
        log_spec(session, "UPDATE", row.name, "; ".join(diffs), user_login)
        session.commit()
        session.refresh(row)
    return {"ok": True, "spec": spec_to_api(row), "changes": "; ".join(diffs)}


def clone_spec(session: Session, name_or_id: str, new_name: str, user_login: str) -> dict:
    """Клонирование спецификации: полная копия строки, кроме ID/Name."""
    base = _find_row(session, name_or_id)
    if base is None:
        return {"ok": False, "error": f"Базовая спецификация {name_or_id!r} не найдена"}
    return create_spec(session, {"name": new_name}, user_login, base_name=base.name)


# ---------------------------------------------------------------------------
# Корзина (мягкое удаление / восстановление)
# ---------------------------------------------------------------------------

def trash_spec(session: Session, name_or_id: str, user_login: str) -> dict:
    """Мягкое удаление: снимок JSON в specification_trash + флаг Deleted (порт delete_spec)."""
    row = _find_row(session, name_or_id)
    if row is None:
        return {"ok": False, "error": f"Спецификация {name_or_id!r} не найдена"}
    if row.deleted:
        return {"ok": False, "error": f"Спецификация {row.name!r} уже в корзине"}

    snapshot = json.dumps(spec_to_api(row), ensure_ascii=False, default=str)
    session.add(
        SpecTrash(spec_name=row.name, original_data=snapshot, deleted_by=user_login)
    )
    row.deleted = True
    row.deleted_by = user_login[:255]
    row.deleted_at = datetime.now()
    log_spec(session, "DELETE", row.name, "Перемещена в корзину", user_login)
    session.commit()
    return {"ok": True, "spec": spec_to_api(row)}


def restore_spec(session: Session, name_or_id: str, user_login: str) -> dict:
    """Восстановление из корзины."""
    row = _find_row(session, name_or_id)
    if row is None:
        return {"ok": False, "error": f"Спецификация {name_or_id!r} не найдена"}
    if not row.deleted:
        return {"ok": False, "error": f"Спецификация {row.name!r} не находится в корзине"}

    row.deleted = False
    row.deleted_by = None
    row.deleted_at = None
    trash_rows = (
        session.query(SpecTrash)
        .filter(SpecTrash.spec_name == row.name, SpecTrash.restored_at.is_(None))
        .order_by(SpecTrash.deleted_at.desc())
        .all()
    )
    now = datetime.now()
    for t in trash_rows:
        t.restored_at = now
        t.restored_by = user_login[:255]
    log_spec(session, "RESTORE", row.name, "Восстановлена из корзины", user_login)
    session.commit()
    return {"ok": True, "spec": spec_to_api(row)}


def get_log(session: Session, spec_name: str | None = None, limit: int = 200) -> dict:
    """Журнал изменений (все записи или по спецификации)."""
    q = session.query(SpecLog)
    if spec_name:
        q = q.filter(SpecLog.spec_name == spec_name)
    rows = q.order_by(SpecLog.id.desc()).limit(max(1, min(int(limit), 1000))).all()
    return {"count": len(rows), "log": [log_to_api(r) for r in rows]}
