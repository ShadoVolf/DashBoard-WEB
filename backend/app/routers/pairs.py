"""REST-эндпоинты подбора пар резонаторов (issue #17): пул, подбор, сохранение."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .. import db
from ..services import pairs_service

router = APIRouter(tags=["pairs"])


def _operator(request: Request) -> str:
    auth = getattr(request.state, "auth", None) or {}
    return auth.get("username", "") or "unknown"


class PoolAddRequest(BaseModel):
    """Добавление в пул: замер по ID или фильтры спецификация/МСК."""

    measureId: int | None = None
    spc: str | None = None
    msk: str | None = None


class IdsRequest(BaseModel):
    ids: list[int] = Field(default_factory=list)


class FormPairsRequest(BaseModel):
    """Параметры подбора (порты Pairs_UI: дефолты max_ppm=0.5, max_ohm=5.0, max_pairs=100)."""

    spec1: str
    spec2: str
    useF: bool = True
    useR: bool = False
    maxPpm: float = Field(0.5, ge=0.0)
    maxOhm: float = Field(5.0, ge=0.0)
    maxPairs: int = Field(100, ge=1, le=10000)
    targetDeltaF: float = 0.0
    algorithm: str = "max_count"


class SavePairsRequest(BaseModel):
    pairs: list[dict] = Field(default_factory=list)
    notes: str = ""


@router.get("/pairs/pool")
def pool(onlyFree: bool = False) -> dict:
    """Пул резонаторов (resonator_pairs_pool)."""
    with db.make_session() as session:
        return pairs_service.load_pool(session, only_free=onlyFree)


@router.post("/pairs/pool/add")
def pool_add(body: PoolAddRequest, request: Request) -> dict:
    """Добавление замера/выборки в пул (идемпотентно по measure_id)."""
    with db.make_session() as session:
        try:
            if body.measureId:
                return pairs_service.add_measure_to_pool(
                    session, body.measureId, user=_operator(request)
                )
            if not body.spc and not body.msk:
                raise ValueError("Нужен measureId или фильтры spc/msk")
            return pairs_service.add_by_filters_to_pool(
                session, spc=body.spc, msk=body.msk, user=_operator(request)
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/pairs/pool/clear")
def pool_clear(request: Request) -> dict:
    """Очистка пула (только свободные записи)."""
    with db.make_session() as session:
        return pairs_service.clear_pool(session, user=_operator(request))


@router.post("/pairs/pool/remove")
def pool_remove(body: IdsRequest, request: Request) -> dict:
    """Удаление записей пула по id."""
    with db.make_session() as session:
        return pairs_service.remove_from_pool(session, body.ids, user=_operator(request))


@router.post("/pairs/pool/reset-used")
def pool_reset_used(request: Request) -> dict:
    """Возврат used-записей пула в free (перед повторным подбором)."""
    with db.make_session() as session:
        return pairs_service.reset_used_in_pool(session, user=_operator(request))


@router.post("/pairs/form")
def form_pairs(body: FormPairsRequest) -> dict:
    """Матричный подбор пар F1−F2 (целевая ΔF) и |R1−R2|, режимы min_diff/max_count."""
    if body.algorithm not in pairs_service.ALGORITHMS:
        raise HTTPException(status_code=400, detail=f"Неизвестный алгоритм: {body.algorithm}")
    with db.make_session() as session:
        pool = pairs_service.load_pool(session)["pool"]
        return pairs_service.form_pairs(
            pool,
            body.spec1,
            body.spec2,
            use_f=body.useF,
            use_r=body.useR,
            max_ppm=body.maxPpm,
            max_ohm=body.maxOhm,
            max_pairs=body.maxPairs,
            target_delta_f=body.targetDeltaF,
            algorithm=body.algorithm,
        )


@router.post("/pairs/save")
def save_pairs(body: SavePairsRequest, request: Request) -> dict:
    """Сохранение выбранных пар: resonator_pairs + пул → used."""
    with db.make_session() as session:
        try:
            return pairs_service.save_pairs(
                session, body.pairs, user=_operator(request), notes=body.notes
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/pairs/saved")
def saved_pairs(
    limit: int = Query(100, ge=1, le=500),
    dateFrom: str | None = None,
    dateTo: str | None = None,
) -> dict:
    """Сохранённые пары из БД (журнал операций — /api/pairs/log)."""
    with db.make_session() as session:
        return pairs_service.saved_pairs(session, limit, dateFrom, dateTo)


@router.get("/pairs/log")
def pairs_log(limit: int = Query(200, ge=1, le=1000)) -> dict:
    """Журнал операций подбора пар (resonator_pairs_log)."""
    from ..models import ResonatorPairsLog

    with db.make_session() as session:
        rows = (
            session.query(ResonatorPairsLog)
            .order_by(ResonatorPairsLog.id.desc())
            .limit(min(int(limit), 1000))
            .all()
        )
        return {
            "count": len(rows),
            "entries": [
                {
                    "id": r.id,
                    "operation": r.operation,
                    "details": r.details,
                    "createdAt": r.created_at.isoformat(sep=" ") if r.created_at else "",
                    "createdBy": r.created_by,
                }
                for r in rows
            ],
        }
