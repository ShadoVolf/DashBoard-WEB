"""REST-эндпоинты спецификаций (этап 2, issue #7).

Жизненный цикл как в DashBoard_New/SpecEditor:
список → просмотр (с нормализацией имени) → правка → журнал;
создание/клонирование; корзина (мягкое удаление) → восстановление.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from .. import db
from ..schemas import CloneRequest, SpecIn
from ..services import spec_service

router = APIRouter(tags=["specs"])


def _login(request: Request) -> str:
    """Логин текущего пользователя для журнала."""
    auth = getattr(request.state, "auth", None) or {}
    return auth.get("username", "unknown")


def _ok_or_404(result: dict) -> dict:
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "Спецификация не найдена"))
    return result


def _ok_or_400(result: dict) -> dict:
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Операция не выполнена"))
    return result


@router.get("/specs")
def list_specs(
    search: str = "",
    trash: bool = Query(False, description="Только корзина (мягко удалённые)"),
    limit: int = Query(500, ge=1, le=2000),
) -> dict:
    with db.make_session() as session:
        return spec_service.list_specs(session, search=search, trash=trash, limit=limit)


@router.get("/spec-log")
def spec_log(
    spec: str | None = Query(None, description="Фильтр по имени спецификации"),
    limit: int = Query(200, ge=1, le=1000),
) -> dict:
    """Журнал изменений спецификаций (specification_log)."""
    with db.make_session() as session:
        return spec_service.get_log(session, spec_name=spec, limit=limit)


@router.get("/specs/{name}")
def get_spec(name: str) -> dict:
    with db.make_session() as session:
        return _ok_or_404(spec_service.get_spec(session, name))


@router.post("/specs")
def create_spec(data: SpecIn, request: Request) -> dict:
    with db.make_session() as session:
        return _ok_or_400(spec_service.create_spec(session, data.model_dump(), _login(request)))


@router.put("/specs/{name}")
def update_spec(name: str, data: SpecIn, request: Request) -> dict:
    with db.make_session() as session:
        return _ok_or_400(spec_service.update_spec(session, name, data.model_dump(), _login(request)))


@router.post("/specs/{name}/clone")
def clone_spec(name: str, body: CloneRequest, request: Request) -> dict:
    """Клонирование: полная копия строки, кроме ID/Name (порт create_spec с base_from)."""
    with db.make_session() as session:
        return _ok_or_400(spec_service.clone_spec(session, name, body.new_name, _login(request)))


@router.delete("/specs/{name}")
def trash_spec(name: str, request: Request) -> dict:
    """Мягкое удаление: снимок в specification_trash + флаг Deleted."""
    with db.make_session() as session:
        return _ok_or_400(spec_service.trash_spec(session, name, _login(request)))


@router.post("/specs/{name}/restore")
def restore_spec(name: str, request: Request) -> dict:
    with db.make_session() as session:
        return _ok_or_400(spec_service.restore_spec(session, name, _login(request)))


@router.get("/specs/{name}/log")
def spec_log_for(name: str, limit: int = Query(200, ge=1, le=1000)) -> dict:
    with db.make_session() as session:
        return spec_service.get_log(session, spec_name=name, limit=limit)
