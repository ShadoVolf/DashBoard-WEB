"""Сервис статистики — порт DashBoard_New/Statistik (issue #9).

Расчёт (N, мин/макс, среднее, медиана, СКО, брак по нормам, выбросы 1.5×IQR,
выход годных, KDE по Сильверману) выполняет math_engine.compute_slot_stats /
gaussian_kde — порт Statistik/Operations.py и ResonatorGraph/polynomial.py
через mathEngine.ts. Сервис группирует измерения по слотам или МСК и
формирует CSV-сводку (разделитель «;», BOM — как в экспорте StatDashboard).
"""

from __future__ import annotations

import csv
import io

from sqlalchemy.orm import Session

from ..models import Psidata, PsiMeasureId
from . import math_engine
from .measurement_service import PARAM_COLUMNS, PARAM_UNITS, _slot_of


def _param_column(param: str) -> str:
    if param not in PARAM_COLUMNS:
        raise ValueError(f"Неизвестный параметр анализа: {param}")
    return PARAM_COLUMNS[param]


def describe(values: list[float], lower: float | None, upper: float | None, clear_anomalies: bool) -> dict:
    """Статистика по произвольному списку значений (расчётный сервис #9)."""
    result = math_engine.compute_slot_stats(values, lower, upper, clear_anomalies)
    return {
        "stats": result.stats.to_dict(),
        "cleanedValues": result.cleaned_values,
    }


def _rows_for_filters(
    session: Session,
    spc: str | None,
    msks: list[str],
    slot_ids: list[int],
    param: str,
) -> list[tuple[Psidata, PsiMeasureId]]:
    """Строки psidata+psi_measure_id по фильтрам спецификация/МСК/слоты."""
    column = _param_column(param)
    q = (
        session.query(Psidata, PsiMeasureId)
        .join(PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id)
    )
    if spc and spc != "Все":
        q = q.filter(Psidata.spc == spc)
    if msks:
        q = q.filter(Psidata.msk.in_(msks))
    rows = q.all()

    if slot_ids:
        want = set(slot_ids)
        rows = [rm for rm in rows if _slot_of(rm[1])[0] in want]
    if column != "f":  # нескалярные параметры могут быть пустыми — отфильтруем ниже
        pass
    return rows


def summary(
    session: Session,
    spc: str | None = None,
    msks: list[str] | None = None,
    slot_ids: list[int] | None = None,
    param: str = "Fr",
    lower: float | None = None,
    upper: float | None = None,
    clear_anomalies: bool = True,
    without_cap: bool = False,
    mode: str = "slots",
    msk_detail_slot: int | None = None,
    kde_points: int = 160,
) -> dict:
    """Групповые сводки по слотам или по МСК + кривые плотности (KDE)."""
    column = _param_column(param)
    msks = msks or []
    slot_ids = slot_ids or []
    rows = _rows_for_filters(session, spc, msks, slot_ids, param)

    def value_of(row: Psidata) -> float:
        if without_cap and param == "FL":
            return float(row.f)  # «Без ёмкости»: FL ← Fr, как в StatDashboard
        v = float(getattr(row, column))
        return v

    groups: dict[str, dict] = {}
    if mode == "msk":
        detail_slot = msk_detail_slot
        for row, measure in rows:
            slot_id, _ = _slot_of(measure)
            if detail_slot is not None and slot_id != detail_slot:
                continue
            key = row.msk or ""
            groups.setdefault(key, []).append(value_of(row))
        order = sorted(groups, key=lambda k: k)
    else:
        for row, measure in rows:
            slot_id, slot_name = _slot_of(measure)
            key = slot_name
            groups.setdefault(key, {"vals": [], "slot_id": slot_id})
            groups[key]["vals"].append(value_of(row))
        order = sorted(groups, key=lambda k: groups[k]["slot_id"])

    out_groups: list[dict] = []
    colors = ["#5fa8e6", "#38bd71", "#f0a848", "#cc99ff", "#ff6b6b", "#87cefa"]
    for idx, key in enumerate(order):
        vals = groups[key]["vals"] if mode == "slots" else groups[key]
        stat = math_engine.compute_slot_stats(vals, lower, upper, clear_anomalies)
        group_out: dict = {
            "key": key,
            "label": key,
            "color": colors[idx % len(colors)],
            "stats": stat.stats.to_dict(),
        }
        if stat.cleaned_values and len(stat.cleaned_values) >= 2:
            kde = math_engine.gaussian_kde(stat.cleaned_values, kde_points)
            group_out["kde"] = {
                "xs": kde.xs,
                "ys": kde.ys,
                "n": len(kde.xs),
            }
        else:
            group_out["kde"] = {"xs": [], "ys": [], "n": 0}
        out_groups.append(group_out)

    return {
        "param": param,
        "unit": PARAM_UNITS.get(param, ""),
        "mode": mode,
        "lowerBound": lower,
        "upperBound": upper,
        "clearAnomalies": clear_anomalies,
        "count": len(out_groups),
        "groups": out_groups,
    }


CSV_HEADER = [
    "Замер/МСК",
    "Макс",
    "Мин",
    "Среднее",
    "Медиана",
    "СКО",
    "Нижняя граница",
    "Верхняя граница",
    "Аномальные",
    "Вне нормы",
    "Всего",
    "Выход годных %",
]


def export_csv(summary_result: dict) -> str:
    """CSV-сводка из результата summary (BOM + «;» — как в StatDashboard exportCsv)."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for g in summary_result.get("groups", []):
        s = g["stats"]
        writer.writerow(
            [
                g["label"],
                f"{s['max']:.3f}",
                f"{s['min']:.3f}",
                f"{s['mean']:.3f}",
                f"{s['median']:.3f}",
                f"{s['std']:.3f}",
                "-" if s["lowerBound"] is None else s["lowerBound"],
                "-" if s["upperBound"] is None else s["upperBound"],
                s["anomalCount"],
                s["badCount"],
                s["total"],
                f"{s['yieldPct']:.2f}",
            ]
        )
    return buf.getvalue()
