"""Слой данных измерений: резонаторы, кривые ТЧХ, партии МСК.

Источник — psidata + psi_measure_id + psidatatemp (порты таблиц DashBoard_New).
Слоты измерений (этапы) соответствуют MEASURE_SLOTS из dasboard_ts/mockDatabase.ts:
1 Входной контроль, 2 После настройки, 3 После ТЦ, 4 Герметизация, 5 ПСИ;
хранятся в psi_measure_id.Program_Type (имя слота).
Источник данных: archive_flag → «Архивная», Virtual_Data → «Временная», иначе «Основная»
(как Archive_View/Archive_Data.py).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Psidata, PsidataTemp, PsiMeasureId

MEASURE_SLOTS: list[dict] = [
    {"id": 1, "name": "Входной контроль"},
    {"id": 2, "name": "После настройки"},
    {"id": 3, "name": "После ТЦ"},
    {"id": 4, "name": "Герметизация"},
    {"id": 5, "name": "ПСИ"},
]

SLOT_ID_BY_NAME = {s["name"]: s["id"] for s in MEASURE_SLOTS}
SLOT_NAME_BY_ID = {s["id"]: s["name"] for s in MEASURE_SLOTS}

SOURCES = ("Все", "Основная", "Временная", "Архивная")

# Скалярный параметр анализа → атрибут Psidata (в скобках — имя колонки БД)
PARAM_COLUMNS: dict[str, str] = {
    "Fr": "f",
    "Fs": "fs_ppm",
    "FL": "fl_ppm",
    "R": "r",
    "C0": "c0",
    "C1": "cq",
    "L1": "l1",
    "Q": "q",
    "Mono": "mono",
    "RcRb": "rc_rb",
}

# Параметр кривой ТЧХ → колонка psidatatemp (как CURVE_PARAMS ResonatorGraphView)
CURVE_PARAM_COLUMNS: dict[str, str] = {
    "fPpm": "f",
    "flPpm": "fl",
    "rOhm": "r",
    "qK": "q",
    "c0Pf": "c0",
    "cqFf": "cq",
    "lMh": "l1",
    "rbOhm": "rb",
}

PARAM_UNITS: dict[str, str] = {
    "Fr": "ppm", "Fs": "ppm", "FL": "ppm", "R": "Ом", "C0": "пФ",
    "C1": "фФ", "L1": "мГн", "Q": "×1000", "Mono": "ppm", "RcRb": "",
}


def source_of(row: Psidata, measure: PsiMeasureId) -> str:
    if measure.archive_flag:
        return "Архивная"
    if row.virtual_data:
        return "Временная"
    return "Основная"


def _slot_of(measure: PsiMeasureId) -> tuple[int, str]:
    slot_id = SLOT_ID_BY_NAME.get(measure.program_type or "", 0)
    slot_name = measure.program_type or "Прочее"
    return slot_id, slot_name


def _record_to_api(row: Psidata, measure: PsiMeasureId) -> dict:
    slot_id, slot_name = _slot_of(measure)
    status = row.status or ("Брак" if row.ko else "Годен")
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
        "status": status if status in ("Годен", "Брак") else ("Брак" if row.ko else "Годен"),
        "defectCode": row.status2 or None,
    }


def list_resonators(
    session: Session,
    spc: str | None = None,
    msk: str | None = None,
    source: str | None = None,
    limit: int = 2000,
) -> dict:
    """Список резонаторов (строки psidata) с фильтрами для графиков/архива."""
    q = (
        session.query(Psidata, PsiMeasureId)
        .join(PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id)
        .order_by(Psidata.measure_id, Psidata.n)
    )
    if spc and spc != "Все":
        q = q.filter(Psidata.spc == spc)
    if msk and msk != "Все":
        q = q.filter(Psidata.msk == msk)
    rows = q.limit(max(1, min(int(limit), 5000))).all()
    out = [_record_to_api(row, measure) for row, measure in rows]
    if source and source != "Все":
        out = [r for r in out if r["source"] == source]
    return {"count": len(out), "resonators": out}


def get_curves(session: Session, ids: list[int], param: str = "fPpm") -> dict:
    """Точки ТЧХ (psidatatemp) для выбранных резонаторов.

    Возвращает {str(id): [[temp, value], ...]}; если кривой нет — пустой список.
    """
    column = CURVE_PARAM_COLUMNS.get(param)
    if column is None:
        raise ValueError(f"Неизвестный параметр кривой: {param}")
    id_list = [int(i) for i in ids if str(i).strip().lstrip("-").isdigit()]
    result: dict[str, list[list[float]]] = {str(i): [] for i in id_list}
    if not id_list:
        return result

    # PsidataTemp.N хранит номер резонатора (строки psidata.N); связь по Measure_ID + N
    rows = (
        session.query(PsidataTemp, Psidata)
        .join(Psidata, (Psidata.measure_id == PsidataTemp.measure_id) & (Psidata.n == PsidataTemp.n))
        .filter(Psidata.id.in_(id_list))
        .order_by(Psidata.id, PsidataTemp.temp)
        .all()
    )
    id_by_key = {
        (row.measure_id, row.n): row.id for row in session.query(Psidata).filter(Psidata.id.in_(id_list))
    }
    for temp_row, _psidata_row in rows:
        rid = id_by_key.get((temp_row.measure_id, temp_row.n))
        if rid is None:
            continue
        value = float(getattr(temp_row, column))
        result[str(rid)].append([temp_row.temp, value])
    return result


def msk_batches(session: Session, spc: str | None = None, limit: int = 500) -> dict:
    """Партии МСК с датой, количеством и списком слотов (для фильтра StatDashboard)."""
    q = session.query(Psidata, PsiMeasureId).join(
        PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id
    )
    if spc and spc != "Все":
        q = q.filter(Psidata.spc == spc)
    rows = q.all()

    meta: dict[str, dict] = {}
    for row, measure in rows:
        batch = meta.setdefault(
            row.msk or "",
            {"msk": row.msk or "", "date": row.date or "", "count": 0, "slots": []},
        )
        batch["count"] += 1
        slot_id, _ = _slot_of(measure)
        if slot_id not in batch["slots"]:
            batch["slots"].append(slot_id)
    batches = sorted(meta.values(), key=lambda b: b["date"], reverse=True)[: max(1, min(int(limit), 1000))]
    return {"count": len(batches), "batches": batches}
