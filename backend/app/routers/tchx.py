"""REST-эндпоинты ТЧХ и резонаторов (issue #11): списки, кривые, анализ."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .. import db
from ..services import measurement_service, tchx_service

router = APIRouter(tags=["tchx"])


class AnalyzeCurve(BaseModel):
    id: int | None = None
    points: list[list[float]] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    """Анализ кривых: точки напрямую или по id резонатора (из БД)."""

    curves: list[AnalyzeCurve] = Field(default_factory=list)
    degree: int = Field(3, ge=1, le=6)
    a: float = -60.0
    b: float = 85.0
    excludeEdges: bool = True
    approxStep: float = Field(1.0, gt=0.0, le=10.0)
    param: str = "fPpm"


@router.get("/tchx/resonators")
def resonators(
    spc: str | None = None,
    msk: str | None = None,
    source: str | None = None,
    limit: int = Query(2000, ge=1, le=5000),
) -> dict:
    """Список резонаторов (строки psidata) с фильтрами источник/спецификация/МСК."""
    with db.make_session() as session:
        return measurement_service.list_resonators(session, spc=spc, msk=msk, source=source, limit=limit)


@router.get("/tchx/curves")
def curves(
    ids: str = Query(..., description="id резонаторов через запятую"),
    param: str = Query("fPpm", description="fPpm|flPpm|rOhm|qK|c0Pf|cqFf|lMh|rbOhm"),
) -> dict:
    """Точки ТЧХ из psidatatemp для выбранных резонаторов."""
    id_list = [i for i in (ids or "").split(",") if i.strip().isdigit()]
    if not id_list:
        return {"curves": {}}
    with db.make_session() as session:
        try:
            data = measurement_service.get_curves(session, [int(i) for i in id_list], param)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"param": param, "curves": data}


@router.post("/tchx/analyze")
def analyze(body: AnalyzeRequest) -> dict:
    """МНК-аппроксимация 2–5, монотонность, Jump+/Jump−, экстремумы Tmax/Tmin."""
    with db.make_session() as session:
        try:
            return tchx_service.analyze(
                session,
                [c.model_dump() for c in body.curves],
                degree=body.degree,
                a_bound=body.a,
                b_bound=body.b,
                exclude_edges=body.excludeEdges,
                approx_step=body.approxStep,
                param=body.param,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
