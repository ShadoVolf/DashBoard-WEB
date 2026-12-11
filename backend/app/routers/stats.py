"""REST-эндпоинты статистики (issue #9): describe, сводки, CSV, партии МСК."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import db
from ..services import stats_service

router = APIRouter(tags=["stats"])


class DescribeRequest(BaseModel):
    """Расчёт статистики по произвольному набору значений."""

    values: list[float] = Field(default_factory=list)
    lower: float | None = None
    upper: float | None = None
    clearAnomalies: bool = True


class SummaryRequest(BaseModel):
    """Групповая сводка по измерениям (StatDashboard)."""

    spc: str | None = None
    msks: list[str] = Field(default_factory=list)
    slotIds: list[int] = Field(default_factory=list)
    param: str = "Fr"
    lower: float | None = None
    upper: float | None = None
    clearAnomalies: bool = True
    withoutCap: bool = False
    mode: str = "slots"  # slots | msk
    mskDetailSlot: int | None = None
    kdePoints: int = Field(160, ge=2, le=500)


def _summary_params(
    spc: str | None,
    msks: str,
    slots: str,
    param: str,
    lower: float | None,
    upper: float | None,
    clear: bool,
    without_cap: bool,
    mode: str,
    msk_detail_slot: int | None,
) -> dict:
    msks_list = [m for m in (msks or "").split(",") if m]
    slots_list = [int(s) for s in (slots or "").split(",") if s.strip().isdigit()]
    return {
        "spc": spc,
        "msks": msks_list,
        "slot_ids": slots_list,
        "param": param,
        "lower": lower,
        "upper": upper,
        "clear_anomalies": clear,
        "without_cap": without_cap,
        "mode": mode,
        "msk_detail_slot": msk_detail_slot,
    }


@router.post("/stats/describe")
def describe(body: DescribeRequest) -> dict:
    return stats_service.describe(body.values, body.lower, body.upper, body.clearAnomalies)


@router.post("/stats/summary")
def summary(body: SummaryRequest) -> dict:
    with db.make_session() as session:
        try:
            return stats_service.summary(
                session,
                spc=body.spc,
                msks=body.msks,
                slot_ids=body.slotIds,
                param=body.param,
                lower=body.lower,
                upper=body.upper,
                clear_anomalies=body.clearAnomalies,
                without_cap=body.withoutCap,
                mode=body.mode,
                msk_detail_slot=body.mskDetailSlot,
                kde_points=body.kdePoints,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/stats/export.csv")
def export_csv(
    spc: str | None = None,
    msks: str = "",
    slots: str = "",
    param: str = Query("Fr"),
    lower: float | None = None,
    upper: float | None = None,
    clear: bool = True,
    withoutCap: bool = False,
    mode: str = Query("slots"),
    mskDetailSlot: int | None = None,
) -> Response:
    """CSV-сводка для скачивания (BOM + разделитель «;»)."""
    params = _summary_params(spc, msks, slots, param, lower, upper, clear, withoutCap, mode, mskDetailSlot)
    with db.make_session() as session:
        try:
            result = stats_service.summary(session, **params)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    csv_text = stats_service.export_csv(result)
    filename = f"Morion_Stat_{spc or 'Все'}_{param}.csv"
    return Response(
        content="\ufeff" + csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/measurements/batches")
def msk_batches(spc: str | None = None, limit: int = Query(500, ge=1, le=1000)) -> dict:
    """Партии МСК для фильтра StatDashboard: дата, количество, слоты."""
    with db.make_session() as session:
        return stats_batches(session, spc, limit)


def stats_batches(session, spc, limit):
    from ..services import measurement_service

    return measurement_service.msk_batches(session, spc=spc, limit=limit)
