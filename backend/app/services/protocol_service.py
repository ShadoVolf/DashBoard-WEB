"""Сервис протоколов и PDF — порт Protocol_Manager + PSI_Specification (issue #15).

Формирование протокола/паспорта ПСИ по МСК и диапазону номеров (порт
Protocol_Print.print_custom_protocol): выборка psidata → фильтр годных по
нормам спецификации → регистрация в psi_measure_protokol_id + снапшот строк
в psi_protokol_archive → PDF (pdf_render, паттерн RoketBot) с QR-кодом замера,
таблицей норм/результатов и графиком ТЧХ. Повторная выгрузка читает снапшот,
а не psidata (как print_archived_protocol).

Веб-версия норм: колонки Fr/Fs/FL/R/C0/C1/L1/Q/Mono/RcRb модели Specification
(сверка соответствия реальным колонкам — в docstring specification.py).
"""

from __future__ import annotations

import os
import re
import statistics
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import (
    Psidata,
    PsidataTemp,
    PsiMeasureId,
    PsiMeasureProtokolId,
    PsiProtokolArchive,
    Specification,
)
from . import pdf_render
from .measurement_service import PARAM_COLUMNS, PARAM_UNITS

# Порядок параметров протокола (как порядок норм спецификации)
PROTOCOL_PARAMS: tuple[str, ...] = ("Fr", "Fs", "FL", "R", "C0", "C1", "L1", "Q", "Mono", "RcRb")

# Подписи параметров в печатной форме (Note_mini из spc_map_table)
PARAM_LABELS: dict[str, str] = {
    "Fr": "Fr, ppm",
    "Fs": "Fs, ppm",
    "FL": "FL, ppm",
    "R": "R, Ом",
    "C0": "C0, пФ",
    "C1": "C1, фФ",
    "L1": "L1, мГн",
    "Q": "Q, ×1000",
    "Mono": "Mono, ppm",
    "RcRb": "Rb/Rc",
}


PSI_TYPES = ("ПСИ", "ОТК", "Паспорт")
_MAX_NUMBERS = 200


def _int_or_str(value) -> int | str:
    """ProtokolN хранится строкой; API отдаёт число, если это возможно."""
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return value or 0


def _nat_sort_key(value: str):
    """Естественная сортировка JN2 < JN10 (порт Protocol_Engine._nat_sort_key)."""
    s = str(value)
    parts = re.split(r"(\d+)", s)
    key: list = []
    for p in parts:
        if p.isdigit():
            key.append((0, int(p)))
        elif p:
            key.append((1, p.lower()))
    return key


def collect_rows(
    session: Session,
    msk: str | None = None,
    numbers: list[str] | None = None,
    measure_id: int | None = None,
    spc: str | None = None,
) -> list[tuple[Psidata, PsiMeasureId]]:
    """Выборка psidata по МСК/номерам/ID замера (как collect_measurements RoketBot)."""
    q = (
        session.query(Psidata, PsiMeasureId)
        .join(PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id)
    )
    if measure_id:
        q = q.filter(Psidata.measure_id == measure_id)
    if msk:
        q = q.filter(Psidata.msk == msk)
    if spc:
        q = q.filter(Psidata.spc == spc)
    norm = [n.upper().strip() for n in (numbers or []) if n and n.strip()]
    if norm:
        q = q.filter(Psidata.n.in_(norm))
    return q.all()


def _status_of_row(spec: Specification | None, row: Psidata) -> tuple[str, str | None, set[str]]:
    """(статус, код брака, бракованные параметры) по нормам — как в протоколе DashBoard_New."""
    if spec is None:
        status = row.status or ("Брак" if row.ko else "Годен")
        return (status if status in ("Годен", "Брак") else "Годен"), None, set()
    norms = spec.norms_dict()
    bad: set[str] = set()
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
            bad.add(param)
    if not bad:
        return "Годен", None, set()
    codes = {norms[p].get("code") for p in bad if norms[p].get("code")}
    return "Брак", (next(iter(codes)) if codes else None), bad


def build_table(
    rows: list[tuple[Psidata, PsiMeasureId]],
    spec: Specification | None,
    only_good: bool = False,
) -> dict:
    """data_df/status_df/stats протокола (порт build_protocol_table RoketBot)."""
    columns = ["Positions", "Numbers"] + list(PROTOCOL_PARAMS) + ["Status"]
    headers = {"Positions": "Позиция", "Numbers": "N резонатора", "Status": "Заключение"}
    for p in PROTOCOL_PARAMS:
        headers[p] = PARAM_LABELS.get(p, p)
    round_map = {p: 3 for p in PROTOCOL_PARAMS}

    norms = spec.norms_dict() if spec else {}
    spc_map = {
        p: {"max": norms.get(p, {}).get("max"), "min": norms.get(p, {}).get("min")}
        for p in PROTOCOL_PARAMS
    }

    data_rows: list[list] = []
    bad_params: list[set] = []
    good_values: dict[str, list[float]] = {p: [] for p in PROTOCOL_PARAMS}
    total_good = 0

    for row, _measure in rows:
        status, _defect, bad = _status_of_row(spec, row)
        if only_good and status != "Годен":
            continue
        values: dict[str, float] = {}
        for p in PROTOCOL_PARAMS:
            value = getattr(row, PARAM_COLUMNS[p])
            values[p] = value
            if status == "Годен":
                good_values[p].append(value)
        data_rows.append(
            [row.id, row.n] + [values[p] for p in PROTOCOL_PARAMS] + [status]
        )
        bad_params.append(bad)
        if status == "Годен":
            total_good += 1

    by_param: dict[str, dict] = {}
    for p in PROTOCOL_PARAMS:
        vals = good_values[p]
        by_param[p] = {
            "Брак": sum(1 for bp in bad_params if p in bp),
            "Годные": len(vals),
            "Макс": max(vals) if vals else None,
            "Мин": min(vals) if vals else None,
            "Среднее": statistics.fmean(vals) if vals else None,
            "СтОткл": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        }
    stats = {
        "by_param": by_param,
        "total": {"Брак": len(data_rows) - total_good, "Годные": total_good},
    }
    return {
        "columns": columns,
        "rows": data_rows,
        "headers": headers,
        "round_map": round_map,
        "bad_params": bad_params,
        "stats": stats,
        "spc_map": spc_map,
    }


def build_view_data(
    rows: list[tuple[Psidata, PsiMeasureId]],
    spec: Specification | None,
    psi_type: str = "ПСИ",
    date_str: str | None = None,
) -> dict:
    """Шапка протокола (порт build_view_data RoketBot / build_view_data_from_archive DashBoard_New)."""
    if rows:
        row, measure = rows[0]
        msk = row.msk or ""
        file_name = row.file or ""
        operator = measure.operator or ""
    else:
        msk = file_name = operator = ""
    nominal = (spec.nominal if spec else "") or ""
    return {
        "MSK": msk,
        "Spc_Text": (spec.name if spec else "") or "",
        "Protokol_Type": psi_type,
        "Position_str": "",
        "Temp": "",
        "Profile": spec.profile if spec else "",
        "Nominal": nominal,
        "LoadType": (spec.load_type if spec else "") or "SERIES",
        "LoadValue": spec.load_value if spec else None,
        "Virtual": 0,
        "FileName": file_name,
        "File_ID": "",
        "Machine_Type": "-",
        "Machine_Serial": "",
        "Poverka": 0,
        "Poverka_Date": "",
        "Operator": operator,
        "Full_Msk": msk,
        "PMI": 0,
        "TCH_Type": "Измерения",
        "TCH_correction": None,
        "F_correction": None,
        "DateStr": date_str or datetime.now().strftime("%d.%m.%Y"),
    }


def chart_series(session: Session, rows: list[tuple[Psidata, PsiMeasureId]], limit: int = 10) -> list[dict]:
    """Серии графика ТЧХ F(T) из psidatatemp (до limit кривых, как на графиках ResonatorGraph)."""
    series: list[dict] = []
    for row, _measure in rows[:limit]:
        points = (
            session.query(PsidataTemp)
            .filter(PsidataTemp.measure_id == row.measure_id)
            .filter(PsidataTemp.n == row.n)
            .order_by(PsidataTemp.temp)
            .all()
        )
        if not points:
            continue
        series.append({"label": row.n, "points": [[p.temp, p.f] for p in points]})
    return series


def _next_protokol_n(session: Session) -> int:
    """MAX(CAST(ProtokolN AS UNSIGNED)) + 1 (порт get_next_protocol_number_archive)."""
    max_n = 0
    for (pn,) in session.query(PsiMeasureProtokolId.protokol_n).all():
        try:
            value = int(str(pn))
        except (TypeError, ValueError):
            continue
        max_n = max(max_n, value)
    return max_n + 1


def create_protocol(
    session: Session,
    msk: str | None = None,
    numbers: list[str] | None = None,
    measure_id: int | None = None,
    spc: str | None = None,
    psi_type: str = "ПСИ",
    customer: str = "",
    dogovor: str = "",
    lot_number: str = "",
    notes: str = "",
    operator: str = "",
) -> dict:
    """Создание протокола: выборка → годные → БД (заголовок + снапшот) → PDF."""
    if psi_type not in PSI_TYPES:
        psi_type = "ПСИ"
    # numbers приходит уже разобранным (router вызывает parse_numbers_input)
    pairs = collect_rows(session, msk=msk, numbers=numbers, measure_id=measure_id, spc=spc)
    if not pairs:
        raise ValueError("Данные не найдены: нет записей psidata по заданным реквизитам")
    if len(pairs) > _MAX_NUMBERS:
        raise ValueError(f"Слишком много записей ({len(pairs)}) — сузьте выборку")

    pairs = sorted(pairs, key=lambda rm: _nat_sort_key(rm[0].n))
    spc_val = spc or pairs[0][0].spc
    spec = session.query(Specification).filter(Specification.name == spc_val).first()

    table = build_table(pairs, spec, only_good=True)
    # only_good=True уже отфильтровал брак в data_rows; отфильтруем сами строки для снапшота:
    good_pairs: list[tuple[Psidata, PsiMeasureId]] = []
    for rm in pairs:
        status, _defect, bad = _status_of_row(spec, rm[0])
        if status == "Годен":
            good_pairs.append(rm)
    if not good_pairs:
        raise ValueError("Нет годных изделий — протокол не сформирован")

    view = build_view_data(good_pairs, spec, psi_type)
    if customer:
        view["Customer"] = customer

    protokol_n = _next_protokol_n(session)
    header = PsiMeasureProtokolId(
        protokol_n=str(protokol_n),
        msk=view["MSK"],
        file=f"protocol_{protokol_n}_{psi_type}.pdf",
        measure_id=good_pairs[0][0].measure_id,
        data_r=datetime.now(),
        count=len(good_pairs),
        spc=spc_val,
        psi_type=psi_type,
        lot_number=lot_number or "",
        dogovor=dogovor or "",
        customer=customer or "",
        make_date=good_pairs[0][0].date or "",
    )
    session.add(header)
    session.flush()

    for row, _measure in good_pairs:
        snapshot = PsiProtokolArchive(measure_protokol_id=header.measure_protokol_id).from_psidata(row)
        session.add(snapshot)
    session.commit()

    chart_path = None
    series = chart_series(session, good_pairs)
    if series:
        try:
            chart_path = pdf_render.tchx_chart_png(series, title=f"ТЧХ F(T) — МСК {view['MSK']}")
        except Exception as exc:  # noqa: BLE001 — график не обязателен
            import logging

            logging.getLogger("dashboard.protocol").warning("График ТЧХ не построен: %s", exc)

    data = {"view": view, "table": table, "protokol_id": header.measure_protokol_id, "protokol_n": protokol_n}
    out_path = pdf_render.make_filename("protocol", f"{view['MSK'] or 'x'}_{psi_type}")
    pdf_render.protocol_pdf(data, out_path, chart_path=chart_path)

    return {
        "id": header.measure_protokol_id,
        "protokolN": protokol_n,
        "psiType": psi_type,
        "msk": view["MSK"],
        "spc": spc_val,
        "tu": spec.tu if spec else "",
        "count": len(good_pairs),
        "totalCount": len(pairs),
        "passCount": len(good_pairs),
        "failCount": len(pairs) - len(good_pairs),
        "filename": os.path.basename(out_path),
        "pdfUrl": f"/api/protocols/{header.measure_protokol_id}/pdf",
        "notes": notes,
    }


def list_protocols(
    session: Session,
    msk: str | None = None,
    spc: str | None = None,
    psi_type: str | None = None,
    numbers: list[str] | None = None,
    limit: int = 100,
) -> dict:
    """Архив протоколов (порт search_protocols RoketBot: реквизиты + Current_Count)."""
    q = session.query(PsiMeasureProtokolId)
    if msk:
        q = q.filter(PsiMeasureProtokolId.msk.like(f"%{msk}%"))
    if spc:
        q = q.filter(PsiMeasureProtokolId.spc == spc)
    if psi_type:
        q = q.filter(PsiMeasureProtokolId.psi_type == psi_type)
    headers = q.order_by(PsiMeasureProtokolId.data_r.desc(), PsiMeasureProtokolId.measure_protokol_id.desc())
    headers = headers.limit(min(int(limit), 500)).all()

    norm_numbers = {n.upper().strip() for n in (numbers or []) if n and n.strip()}
    out = []
    for h in headers:
        snapshots = (
            session.query(PsiProtokolArchive)
            .filter(PsiProtokolArchive.measure_protokol_id == h.measure_protokol_id)
            .all()
        )
        current = len(snapshots)
        if norm_numbers and not {s.n.upper().strip() for s in snapshots} & norm_numbers:
            continue
        out.append(
            {
                "id": h.measure_protokol_id,
                "protokolN": _int_or_str(h.protokol_n),
                "psiType": h.psi_type or "ОТК",
                "msk": h.msk or "",
                "spc": h.spc or "",
                "date": h.data_r.strftime("%d.%m.%Y %H:%M") if h.data_r else "",
                "measureId": h.measure_id,
                "countItems": current,
                "totalItems": h.count,
                "customer": h.customer or "",
                "pdfUrl": f"/api/protocols/{h.measure_protokol_id}/pdf",
            }
        )
    return {"count": len(out), "protocols": out}


def get_protocol(session: Session, pid: int) -> dict:
    """Заголовок + строки снапшота + нормы/статистика для печатной формы (порт get_protocol_by_id)."""
    header = session.get(PsiMeasureProtokolId, pid)
    if header is None:
        raise ValueError(f"Протокол id={pid} не найден")
    snapshots = (
        session.query(PsiProtokolArchive)
        .filter(PsiProtokolArchive.measure_protokol_id == pid)
        .all()
    )
    snapshots.sort(key=lambda s: _nat_sort_key(s.n))
    spec = session.query(Specification).filter(Specification.name == header.spc).first()

    # Таблица из снапшота (строки уже сохранены только годные)
    columns = ["Positions", "Numbers"] + list(PROTOCOL_PARAMS) + ["Status"]
    headers = {"Positions": "Позиция", "Numbers": "N резонатора", "Status": "Заключение"}
    for p in PROTOCOL_PARAMS:
        headers[p] = PARAM_LABELS.get(p, p)
    rows: list[list] = []
    bad_params: list[set] = []
    good_values: dict[str, list[float]] = {p: [] for p in PROTOCOL_PARAMS}
    for s in snapshots:
        values = [getattr(s, PARAM_COLUMNS[p]) for p in PROTOCOL_PARAMS]
        rows.append([s.id, s.n] + values + ["Годен"])
        bad_params.append(set())
        for p, v in zip(PROTOCOL_PARAMS, values, strict=False):
            good_values[p].append(v)
    by_param = {}
    for p in PROTOCOL_PARAMS:
        vals = good_values[p]
        by_param[p] = {
            "Брак": 0,
            "Годные": len(vals),
            "Макс": max(vals) if vals else None,
            "Мин": min(vals) if vals else None,
            "Среднее": statistics.fmean(vals) if vals else None,
            "СтОткл": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        }
    norms = spec.norms_dict() if spec else {}
    table = {
        "columns": columns,
        "rows": rows,
        "headers": headers,
        "round_map": {p: 3 for p in PROTOCOL_PARAMS},
        "bad_params": bad_params,
        "stats": {"by_param": by_param, "total": {"Брак": 0, "Годные": len(rows)}},
        "spc_map": {
            p: {"max": norms.get(p, {}).get("max"), "min": norms.get(p, {}).get("min")}
            for p in PROTOCOL_PARAMS
        },
    }
    rows_for_view = []
    for s in snapshots:
        fake = Psidata(
            id=s.id, measure_id=s.measure_id, n=s.n, msk=s.msk, spc=s.spc, date=s.date,
            file=s.file, f=s.f, fs_ppm=s.fs_ppm, fl_ppm=s.fl_ppm, fmax=s.fmax, fmin=s.fmin,
            fptp=s.fptp, slope=s.slope, mono=s.mono, mono_t=s.mono_t, turn_over=s.turn_over,
            r=s.r, q=s.q, c0=s.c0, cq=s.cq, l1=s.l1, rb=s.rb, rc_rb=s.rc_rb,
            extr_1=s.extr_1, extr_2=s.extr_2, spur=s.spur,
        )
        fake_measure = PsiMeasureId(measure_id=s.measure_id, operator="", file=s.file)
        rows_for_view.append((fake, fake_measure))
    view = build_view_data(rows_for_view, spec, header.psi_type or "ПСИ")
    view["Customer"] = header.customer or ""

    return {
        "id": header.measure_protokol_id,
        "protokolN": _int_or_str(header.protokol_n),
        "psiType": header.psi_type or "ОТК",
        "msk": header.msk or "",
        "spc": header.spc or "",
        "tu": spec.tu if spec else "",
        "date": header.data_r.strftime("%d.%m.%Y %H:%M") if header.data_r else "",
        "measureId": header.measure_id,
        "customer": header.customer or "",
        "dogovor": header.dogovor or "",
        "lotNumber": header.lot_number or "",
        "makeDate": header.make_date or "",
        "count": len(rows),
        "columns": columns,
        "roundMap": table["round_map"],
        "rows": rows,
        "headers": headers,
        "norms": {
            p: norms.get(p, {}) for p in PROTOCOL_PARAMS
        },
        "paramUnits": {p: PARAM_UNITS.get(p, "") for p in PROTOCOL_PARAMS},
        "stats": table["stats"],
        "pdfUrl": f"/api/protocols/{pid}/pdf",
    }


def protocol_pdf_bytes(session: Session, pid: int) -> bytes:
    """Повторная выгрузка PDF из снапшота (порт print_archived_protocol; QR = ID протокола)."""
    info = get_protocol(session, pid)
    header = session.get(PsiMeasureProtokolId, pid)
    spec = session.query(Specification).filter(Specification.name == header.spc).first()
    psi_type = (header.psi_type or "ПСИ") if header else "ПСИ"
    view = build_view_data([], spec, psi_type)
    view["MSK"] = header.msk if header else ""
    view["FileName"] = header.file if header else ""
    view["DateStr"] = header.data_r.strftime("%d.%m.%Y") if header and header.data_r else ""
    view["Customer"] = header.customer if header else ""
    table = {
        "columns": info["columns"],
        "rows": info["rows"],
        "headers": info["headers"],
        "round_map": info["roundMap"],
        "bad_params": [],
        "stats": info["stats"],
        "spc_map": {
            p: {"max": info["norms"].get(p, {}).get("max"), "min": info["norms"].get(p, {}).get("min")}
            for p in PROTOCOL_PARAMS
        },
    }
    data = {"view": view, "table": table, "protokol_id": pid, "protokol_n": info.get("protokolN")}
    # график ТЧХ строится из psidatatemp по measure_id/номерам снапшота (если точки ещё в БД)
    chart_path = None
    snapshot_rows = session.query(PsiProtokolArchive).filter(
        PsiProtokolArchive.measure_protokol_id == pid
    ).all()
    chart_rows = []
    for s in snapshot_rows:
        row = Psidata(measure_id=s.measure_id, n=s.n)
        chart_rows.append((row, None))
    series = chart_series(session, chart_rows)
    if series:
        try:
            chart_path = pdf_render.tchx_chart_png(series, title=f"ТЧХ F(T) — МСК {view['MSK']}")
        except Exception as exc:  # noqa: BLE001 — график не обязателен
            import logging

            logging.getLogger("dashboard.protocol").warning("График ТЧХ не построен: %s", exc)
    out_path = pdf_render.make_filename("protocol", f"arch_{pid}_{info.get('psiType', 'ПСИ')}")
    pdf_render.protocol_pdf(data, out_path, chart_path=chart_path)
    with open(out_path, "rb") as f:
        content = f.read()
    os.unlink(out_path)
    return content
