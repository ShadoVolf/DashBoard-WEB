"""Сервис архива БД — порт DashBoard_New/Archive_View (issue #13).

Каскадный фильтр Источник → Тип → Спецификация → МСК → Дата → Файл
(Archive_Cascade.py + Archive_Data.py), поиск по номерам резонаторов
(parse_numbers_input + поиск по N), температурные таблицы записей
(psidatatemp), экспорт CSV и журнал действий пользователя
(Archive_ActionsLog.py + Archive_Delete.py).

Отличия от десктопа, осознанные при порте:
- «Источник» в вебе — вычисляемый признак строки (archive_flag → «Архивная»,
  Virtual_Data → «Временная», иначе «Основная»), а не физическая таблица
  psidata/psidata_temporary/psidata_archive: веб-БД одна (см. measurement_service).
- Тип резонатора = specification.NameR, связь с записью через psidata.Spc =
  specification.Name (как get_archive_specs_by_type).
- Статус Годен/Брак пересчитывается по нормам спецификации на лету
  (build_archive_status_df); при отсутствии активных норм используется
  сохранённый psidata.Status.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import Psidata, PsidataActionsLog, PsidataDeletedLog, PsidataTemp, PsiMeasureId, Specification
from .measurement_service import (
    PARAM_COLUMNS,
    PARAM_UNITS,
    _slot_of,
    source_of,
)

ALL = "Все"
ALL_MSK = "Все МСК"
ALL_DATES = "Все даты"
ALL_FILES = "Все файлы"

SOURCES = ("Основная", "Временная", "Архивная", "Все")

CSV_HEADER = [
    "ID", "Measure_ID", "Источник", "Спецификация", "МСК", "Дата", "Слот", "Номер",
    "Fr", "R", "C0", "C1", "L1", "Q", "Fptp", "Mono", "Статус",
]

# --- Парсинг ввода номеров (порт Archive_Data.parse_numbers_input) ---

_NUM_SPLIT_RE = re.compile(r"[,;\s]+")
_NUM_RANGE_RE = re.compile(r"^([A-Za-z]*)(\d+)\s*-\s*([A-Za-z]*)(\d+)$")
# Префикс/номер с дефисами внутри ('ET-001', '826-88-001'): префикс + завершающие цифры
_NUM_PART_RE = re.compile(r"^(.*?)(\d+)$")
_NUM_RANGE_LIMIT = 10000


def parse_numbers_input(text: str) -> list[str] | None:
    """'JN4450' | 'JN4450,JN4451' | 'JN4450-JN4460' | 'JN4450-4460' → список номеров.

    Диапазон разворачивается с сохранением префикса и ширины числа. В веб-версии
    префикс может содержать дефисы ('ET-001-ET-003', '826-88-001-826-88-003').
    Возвращает None, если ввод не распознан как номера (тогда поиск
    выполняется подстрокой).
    """
    raw = (text or "").strip()
    if not raw:
        return None
    result: list[str] = []
    for chunk in _NUM_SPLIT_RE.split(raw):
        if not chunk:
            continue
        expanded = _expand_range_token(chunk)
        if expanded is None:
            result.append(chunk.upper())
        else:
            result.extend(expanded)
    result = sorted(set(result))
    return result or None


def _expand_range_token(chunk: str) -> list[str] | None:
    """Разворот одного токена-диапазона; None — токен не диапазон (одиночный номер).

    Правила (чтобы одиночные номера с дефисами не принимались за диапазон):
    1) простой диапазон JN4450-4460 — регулярка;
    2) диапазон с дефисами внутри и РАВНЫМИ префиксами половин:
       ET-001-ET-003, 26-6130-001-26-6130-010;
    3) короткая форма: левая половина — префикс+цифры, правая — чистые цифры
       той же ширины: 26-6130-001-010.
    """
    m = _NUM_RANGE_RE.match(chunk)
    if m:
        prefix = (m.group(1) or m.group(3) or "").upper()
        left, right = m.group(2), m.group(4)
        a, b = int(left), int(right)
        if a > b:
            a, b = b, a
        width = max(len(left), len(right))
        if b - a > _NUM_RANGE_LIMIT:
            return None
        return [f"{prefix}{i:0{width}d}" for i in range(a, b + 1)]

    candidates = []
    for i, ch in enumerate(chunk):
        if ch != "-":
            continue
        left, right = chunk[:i], chunk[i + 1 :]
        if not (left and right and left[-1].isdigit() and right[-1].isdigit()):
            continue
        ml, mr = _NUM_PART_RE.match(left), _NUM_PART_RE.match(right)
        if not ml or not mr:
            continue
        candidates.append((ml, mr))

    # 2) равные префиксы половин
    for ml, mr in candidates:
        if ml.group(1) and ml.group(1) == mr.group(1):
            return _expand_from(ml, mr)

    # 3) правая половина — чистые цифры той же ширины, что цифры левой
    short = [
        (ml, mr)
        for ml, mr in candidates
        if mr.group(1) == "" and len(mr.group(2)) == len(ml.group(2))
    ]
    if len(short) == 1:
        return _expand_from(*short[0])

    return None


def _expand_from(ml, mr) -> list[str] | None:
    prefix = (ml.group(1) or mr.group(1)).upper()
    a, b = int(ml.group(2)), int(mr.group(2))
    if a > b:
        a, b = b, a
    width = max(len(ml.group(2)), len(mr.group(2)))
    if b - a > _NUM_RANGE_LIMIT:
        return None
    return [f"{prefix}{i:0{width}d}" for i in range(a, b + 1)]


def _source_matches(source: str, row: Psidata, measure: PsiMeasureId) -> bool:
    if not source or source == ALL:
        return True
    return source_of(row, measure) == source


def _load_spec_norms(session: Session) -> dict[str, Specification]:
    return {s.name: s for s in session.query(Specification).all()}


def _compute_status(spec: Specification | None, row: Psidata) -> tuple[str, str | None, list[str]]:
    """(статус, код брака, бракованные параметры) по нормам спецификации.

    Порт _compute_param_masks/_compute_spec_status (Archive_Helpers.py):
    каждая активная норма (use=True и задан min/max) должна выполняться.
    """
    if spec is None:
        status = row.status or ("Брак" if row.ko else "Годен")
        return (status if status in ("Годен", "Брак") else "Годен"), (row.status2 or None), []
    norms = spec.norms_dict()
    bad: list[str] = []
    for param, norm in norms.items():
        if not norm.get("use"):
            continue
        col = PARAM_COLUMNS.get(param)
        if col is None:
            continue
        value = getattr(row, col, None)
        lo, hi = norm.get("min"), norm.get("max")
        if lo is None and hi is None:
            continue
        if value is None or (lo is not None and value < lo) or (hi is not None and value > hi):
            bad.append(param)
    if not bad:
        return "Годен", None, []
    codes = {norms[p].get("code") for p in bad if norms[p].get("code")}
    return "Брак", (next(iter(codes)) if codes else None), bad


def _row_to_dict(row: Psidata, measure: PsiMeasureId, spec: Specification | None) -> dict:
    slot_id, slot_name = _slot_of(measure)
    status, defect, bad_params = _compute_status(spec, row)
    return {
        "id": row.id,
        "measureId": row.measure_id,
        "source": source_of(row, measure),
        "slotId": slot_id,
        "slotName": slot_name,
        "resonatorType": row.spc or "",
        "spc": row.spc or "",
        "msk": row.msk or "",
        "date": row.date or "",
        "file": row.file or "",
        "nRaw": row.n or "",
        "position": row.id,
        "Fr": row.f,
        "Fs": row.fs_ppm,
        "FL": row.fl_ppm,
        "R": row.r,
        "C0": row.c0,
        "C1": row.cq,
        "L1": row.l1,
        "Q": row.q,
        "Fmax": row.fmax,
        "Fmin": row.fmin,
        "Fptp": row.fptp,
        "Mono": row.mono,
        "MonoT": row.mono_t,
        "Slope": row.slope,
        "TurnOver": row.turn_over,
        "Rb": row.rb,
        "RcRb": row.rc_rb,
        "Spur": row.spur,
        "status": status,
        "defectCode": defect,
        "badParams": bad_params,
    }


def _base_query(session: Session):
    return session.query(Psidata, PsiMeasureId).join(
        PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id
    )


class ArchiveFilters:
    """Каскадные фильтры архива (значения-сентинелы уже сняты)."""

    def __init__(
        self,
        source: str = ALL,
        rtype: str = ALL,
        spc: str = ALL,
        msk: str = ALL_MSK,
        date: str = ALL_DATES,
        file: str = ALL_FILES,
        measure_id: int | None = None,
        numbers: list[str] | None = None,
        status: str = ALL,
    ) -> None:
        self.source = source
        self.rtype = rtype
        self.spc = spc
        self.msk = msk
        self.date = date
        self.file = file
        self.measure_id = measure_id
        self.numbers = numbers
        self.status = status

    def spc_names(self, session: Session) -> list[str]:
        """Спецификации, входящие в фильтр (с учётом типа резонатора)."""
        q = session.query(Specification.name)
        if self.rtype and self.rtype != ALL:
            q = q.filter(Specification.name_r == self.rtype)
        if self.spc and self.spc != ALL:
            q = q.filter(Specification.name == self.spc)
        names = [r[0] for r in q.all()]
        if not names:  # данные psidata.Spc могут не иметь строки в specification
            names = [self.spc] if (self.spc and self.spc != ALL) else []
        return names

    def apply_sql(self, q, number_norms: list[str] | None = None):
        """SQL-условия каскада: MSK/Spc/Date/File/Measure_ID/N."""
        if self.measure_id:
            q = q.filter(Psidata.measure_id == self.measure_id)
        elif self.numbers:
            if number_norms:
                q = q.filter(Psidata.n.in_(number_norms))
        elif self.msk and self.msk != ALL_MSK:
            q = q.filter(Psidata.msk == self.msk)
            if self.spc and self.spc != ALL:
                q = q.filter(Psidata.spc == self.spc)
            if self.date and self.date != ALL_DATES:
                q = q.filter(Psidata.date == self.date)
            if self.file and self.file != ALL_FILES:
                q = q.filter(Psidata.file == self.file)
        elif self.spc and self.spc != ALL:
            q = q.filter(Psidata.spc == self.spc)
            if self.date and self.date != ALL_DATES:
                q = q.filter(Psidata.date == self.date)
        return q


def cascade_options(
    session: Session,
    source: str = ALL,
    rtype: str = ALL,
    spc: str = ALL,
    msk: str = ALL_MSK,
    date: str = ALL_DATES,
) -> dict:
    """Опции каскадных фильтров (ленивая загрузка уровней, как Archive_Cascade.py).

    Каждый уровень считается по данным, отфильтрованным предыдущими уровнями.
    """
    q = session.query(Specification.name_r).distinct()
    if spc and spc != ALL:
        q = q.filter(Specification.name == spc)
    rtypes = sorted({r[0] for r in q.all() if r[0]})

    if rtype and rtype != ALL and rtypes:
        spec_q = session.query(Specification.name).filter(Specification.name_r == rtype)
        if spc and spc != ALL:
            spec_q = spec_q.filter(Specification.name == spc)
        spc_names = {r[0] for r in spec_q.all() if r[0]}
    elif spc and spc != ALL:
        spc_names = {spc}
    else:
        spc_names = {r[0] for r in session.query(Specification.name).all() if r[0]}
    if not spc_names:  # данные psidata.Spc могут не иметь строки в specification
        spc_names = {r[0] for r in session.query(Psidata.spc).distinct().all() if r[0]}

    msk_q = session.query(Psidata.msk).distinct()
    if spc_names:
        msk_q = msk_q.filter(Psidata.spc.in_(spc_names))
    msks = sorted({r[0] for r in msk_q.all() if r[0]})

    date_q = session.query(Psidata.date).distinct()
    if msk and msk != ALL_MSK:
        date_q = date_q.filter(Psidata.msk == msk)
        if spc_names:
            date_q = date_q.filter(Psidata.spc.in_(spc_names))
    elif spc_names:
        date_q = date_q.filter(Psidata.spc.in_(spc_names))
    dates = sorted({r[0] for r in date_q.all() if r[0]})

    file_q = session.query(Psidata.file).distinct()
    if msk and msk != ALL_MSK:
        file_q = file_q.filter(Psidata.msk == msk)
        if spc_names:
            file_q = file_q.filter(Psidata.spc.in_(spc_names))
        if date and date != ALL_DATES:
            file_q = file_q.filter(Psidata.date == date)
    elif spc_names:
        file_q = file_q.filter(Psidata.spc.in_(spc_names))
    files = sorted({r[0] for r in file_q.all() if r[0]})

    return {
        "sources": list(SOURCES),
        "types": rtypes,
        "specs": sorted(spc_names),
        "msks": msks,
        "dates": dates,
        "files": files,
    }


def _norm_numbers(numbers: list[str]) -> list[str]:
    return [n.upper().strip() for n in numbers if n and n.strip()]


def search(
    session: Session,
    filters: ArchiveFilters,
    only_good: bool = False,
    number_query: str = "",
    page: int = 1,
    page_size: int = 50,
) -> dict:
    """Основной поиск записей архива: каскад + поиск по номерам + пагинация.

    Поиск по номерам выполняется по всей активной выборке и игнорирует
    каскадные фильтры (как в DashBoard_New: приоритет numbers > остальное).
    """
    specs = _load_spec_norms(session)

    numbers: list[str] | None = None
    numbers_raw: list[str] = []
    if number_query.strip():
        parsed = parse_numbers_input(number_query)
        if parsed:
            numbers = _norm_numbers(parsed)
        else:
            numbers_raw = [t for t in re.split(r"[,;\s]+", number_query.strip()) if t]

    q = _base_query(session)
    if numbers:
        q = q.filter(Psidata.n.in_(numbers))
    elif numbers_raw:  # нераспознанные токены — подстрока по номеру (LIKE %tok%)
        from sqlalchemy import or_

        q = q.filter(or_(*[Psidata.n.like(f"%{t}%") for t in numbers_raw]))
    else:
        q = filters.apply_sql(q)

    pairs = q.order_by(Psidata.measure_id, Psidata.n, Psidata.id).all()
    if numbers and not pairs:
        # точное совпадение не нашлось — подстрочный фолбэк по номерам
        from sqlalchemy import or_

        q = _base_query(session).filter(
            or_(*[Psidata.n.like(f"%{n}%") for n in numbers])
        )
        pairs = q.order_by(Psidata.measure_id, Psidata.n, Psidata.id).all()
    rows = [(row, measure) for row, measure in pairs if _source_matches(filters.source, row, measure)]

    out: list[dict] = []
    for row, measure in rows:
        item = _row_to_dict(row, measure, specs.get(row.spc))
        if filters.status and filters.status != ALL and item["status"] != filters.status:
            continue
        if only_good and item["status"] != "Годен":
            continue
        out.append(item)

    total = len(out)
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), 500))
    start = (page - 1) * page_size
    return {
        "total": total,
        "page": page,
        "pageSize": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "rows": out[start : start + page_size],
    }


def temp_table(
    session: Session,
    record_id: int | None = None,
    measure_id: int | None = None,
    number: str | None = None,
) -> dict:
    """Температурная таблица записи: точки psidatatemp (порция Archive_Data.load_archive_temperatures)."""
    base = _base_query(session)
    row: Psidata | None = None
    measure: PsiMeasureId | None = None
    if record_id:
        found = base.filter(Psidata.id == record_id).first()
        if not found:
            raise ValueError(f"Запись архива id={record_id} не найдена")
        row, measure = found
    elif measure_id and number:
        found = (
            base.filter(Psidata.measure_id == measure_id)
            .filter(Psidata.n == number)
            .first()
        )
        if not found:
            raise ValueError(f"Запись архива {measure_id}/{number} не найдена")
        row, measure = found
    else:
        raise ValueError("Нужен recordId или measureId+number")

    points = (
        session.query(PsidataTemp)
        .filter(PsidataTemp.measure_id == row.measure_id)
        .filter(PsidataTemp.n == row.n)
        .order_by(PsidataTemp.temp)
        .all()
    )
    specs = _load_spec_norms(session)
    item = _row_to_dict(row, measure, specs.get(row.spc))
    item["points"] = [
        {
            "temp": p.temp,
            "fPpm": p.f,
            "flPpm": p.fl,
            "rOhm": p.r,
            "qK": p.q,
            "c0Pf": p.c0,
            "rbOhm": p.rb,
        }
        for p in points
    ]
    return item


def export_csv(session: Session, filters: ArchiveFilters, number_query: str = "") -> str:
    """CSV-экспорт выбранной выборки (BOM + «;», как в экспорте ArchiveView)."""
    result = search(session, filters, number_query=number_query, page=1, page_size=500)
    rows = result["rows"]
    # пагинация не нужна — выгружаем всё постранично
    all_rows: list[dict] = list(rows)
    page = 2
    while len(all_rows) < result["total"] and page <= 200:
        chunk = search(session, filters, number_query=number_query, page=page, page_size=500)
        if not chunk["rows"]:
            break
        all_rows.extend(chunk["rows"])
        page += 1

    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for r in all_rows:
        writer.writerow(
            [
                r["id"], r["measureId"], r["source"], r["spc"], r["msk"], r["date"],
                r["slotName"], r["nRaw"], r["Fr"], r["R"], r["C0"], r["C1"], r["L1"],
                r["Q"], r["Fptp"], r["Mono"], r["status"],
            ]
        )
    return buf.getvalue()


def _row_snapshot_json(row: Psidata) -> str:
    data = {
        col: getattr(row, col)
        for col in (
            "measure_id", "n", "msk", "spc", "date", "file", "psi_type", "status",
            "status2", "anomal_status", "virtual_data", "ko", "ko_f", "filtr_freq",
            "ftgk", "rtgk", "f", "fs_ppm", "fl_ppm", "fmax", "fmin", "fptp", "slope",
            "mono", "mono_t", "turn_over", "r", "q", "c0", "cq", "l1", "rb", "rc_rb",
            "extr_1", "extr_2", "spur",
        )
    }
    return json.dumps(data, ensure_ascii=False, default=str)


def _insert_row_from_snapshot(data: dict) -> Psidata:
    row = Psidata()
    for col, value in data.items():
        if hasattr(row, col):
            setattr(row, col, value)
    return row


def delete_rows(session: Session, ids: list[int], operator: str = "") -> dict:
    """Удаление записей с JSON-снимком и журналированием (порт Archive_Delete.py)."""
    ids = [int(i) for i in ids if str(i).strip().lstrip("-").isdigit()]
    if not ids:
        raise ValueError("Не выбраны записи для удаления")
    rows = session.query(Psidata).filter(Psidata.id.in_(ids)).all()
    if not rows:
        raise ValueError("Записи не найдены")

    by_msk: dict[str, list[Psidata]] = defaultdict(list)
    for row in rows:
        by_msk[row.msk or ""].append(row)
        session.add(
            PsidataDeletedLog(
                measure_id=row.measure_id,
                msk=row.msk or "",
                n_number=row.n or "",
                operator=operator,
                row_data=_row_snapshot_json(row),
            )
        )
    log = PsidataActionsLog(
        action="delete",
        source_table="psidata",
        target_table="psidata_deleted_resonators_log",
        msk="; ".join(by_msk.keys())[:50] or None,
        n_numbers=", ".join(sorted({r.n or "" for r in rows}))[:500],
        rows_main=len(rows),
        operator=operator,
        notes=f"Удалено записей: {len(rows)} (ID: {', '.join(str(i) for i in ids)[:400]})",
    )
    session.add(log)
    for row in rows:
        session.delete(row)
    session.commit()
    return {"deleted": len(rows), "logId": log.id}


def restore_deleted_row(session: Session, deleted_log_id: int, operator: str = "") -> dict:
    """Восстановление одной удалённой записи по id строки журнала удалений
    (порт Archive_Delete.restore_log_entry)."""
    entry = session.get(PsidataDeletedLog, deleted_log_id)
    if entry is None:
        raise ValueError(f"Запись журнала удалений id={deleted_log_id} не найдена")
    if entry.restored:
        raise ValueError("Запись уже восстановлена")
    data = json.loads(entry.row_data or "{}")
    if not data:
        raise ValueError("Снимок строки пуст — восстановление невозможно")
    row = _insert_row_from_snapshot(data)
    session.add(row)
    session.flush()
    entry.restored = True
    entry.restored_at = datetime.now()
    entry.restored_by = operator or ""
    session.add(
        PsidataActionsLog(
            action="restore",
            source_table="psidata_deleted_resonators_log",
            target_table="psidata",
            msk=entry.msk or None,
            measure_id=entry.measure_id,
            n_numbers=entry.n_number or "",
            rows_main=1,
            operator=operator,
            notes=f"Восстановлена запись {entry.n_number} (лог удалений #{entry.id})",
        )
    )
    session.commit()
    return {"restored": 1, "psidataId": row.id, "n": row.n}


def actions_log(session: Session, limit: int = 200) -> dict:
    """Журнал действий пользователя (аналог read_log Archive_ActionsLog.py)."""
    q = session.query(PsidataActionsLog).order_by(PsidataActionsLog.action_date.desc())
    if int(limit) > 0:
        q = q.limit(min(int(limit), 1000))
    out = []
    for e in q.all():
        out.append(
            {
                "id": e.id,
                "action": e.action,
                "msk": e.msk,
                "measureId": e.measure_id,
                "numbers": e.n_numbers,
                "rowsMain": e.rows_main,
                "rowsTemp": e.rows_temp,
                "operator": e.operator,
                "actionDate": e.action_date.isoformat(sep=" ") if e.action_date else "",
                "status": e.status,
                "restored": e.restored,
                "notes": e.notes,
            }
        )
    return {"count": len(out), "entries": out}


def deleted_log(session: Session, only_active: bool = True, limit: int = 200) -> dict:
    """Журнал удалённых резонаторов (восстановимых)."""
    q = session.query(PsidataDeletedLog).order_by(PsidataDeletedLog.deleted_at.desc())
    if only_active:
        q = q.filter(PsidataDeletedLog.restored.is_(False))
    rows = q.limit(min(int(limit), 1000)).all()
    return {
        "count": len(rows),
        "entries": [
            {
                "id": e.id,
                "measureId": e.measure_id,
                "msk": e.msk,
                "n": e.n_number,
                "operator": e.operator,
                "deletedAt": e.deleted_at.isoformat(sep=" ") if e.deleted_at else "",
                "restored": e.restored,
            }
            for e in rows
        ],
    }


__all__ = [
    "ALL",
    "ALL_DATES",
    "ALL_FILES",
    "ALL_MSK",
    "ArchiveFilters",
    "CSV_HEADER",
    "PARAM_UNITS",
    "SOURCES",
    "actions_log",
    "cascade_options",
    "delete_rows",
    "deleted_log",
    "export_csv",
    "parse_numbers_input",
    "restore_deleted_row",
    "search",
    "temp_table",
]
