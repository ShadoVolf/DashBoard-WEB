"""REST-эндпоинты архива БД (issue #13): cascade, search, temp-table, export, журнал."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import db
from ..services import archive_service

router = APIRouter(tags=["archive"])


def _operator(request: Request) -> str:
    auth = getattr(request.state, "auth", None) or {}
    return auth.get("username", "") or "unknown"


def _filters(
    source: str,
    rtype: str,
    spc: str,
    msk: str,
    date: str,
    file: str,
    measure_id: int | None,
    status: str,
) -> archive_service.ArchiveFilters:
    return archive_service.ArchiveFilters(
        source=source or "Все",
        rtype=rtype or "Все",
        spc=spc or "Все",
        msk=msk or archive_service.ALL_MSK,
        date=date or archive_service.ALL_DATES,
        file=file or archive_service.ALL_FILES,
        measure_id=measure_id,
        status=status or "Все",
    )


@router.get("/archive/cascade")
def cascade(
    source: str = "Все",
    rtype: str = "Все",
    spc: str = "Все",
    msk: str = archive_service.ALL_MSK,
    date: str = archive_service.ALL_DATES,
) -> dict:
    """Опции каскадных фильтров: Источник → Тип → Спецификация → МСК → Дата → Файл."""
    with db.make_session() as session:
        return archive_service.cascade_options(session, source, rtype, spc, msk, date)


@router.get("/archive/search")
def search(
    source: str = "Все",
    rtype: str = "Все",
    spc: str = "Все",
    msk: str = archive_service.ALL_MSK,
    date: str = archive_service.ALL_DATES,
    file: str = archive_service.ALL_FILES,
    measureId: int | None = None,
    status: str = "Все",
    onlyGood: bool = False,
    numbers: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=500),
) -> dict:
    """Поиск записей архива: каскадные фильтры + номера (JN4450 | JN4450-JN4460)."""
    filters = _filters(source, rtype, spc, msk, date, file, measureId, status)
    with db.make_session() as session:
        return archive_service.search(
            session, filters, only_good=onlyGood, number_query=numbers, page=page, page_size=pageSize
        )


@router.get("/archive/temp-table")
def temp_table(
    recordId: int | None = None,
    measureId: int | None = None,
    number: str | None = None,
) -> dict:
    """Температурная таблица записи (точки psidatatemp)."""
    with db.make_session() as session:
        try:
            return archive_service.temp_table(session, recordId, measureId, number)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/archive/export.csv")
def export_csv(
    source: str = "Все",
    rtype: str = "Все",
    spc: str = "Все",
    msk: str = archive_service.ALL_MSK,
    date: str = archive_service.ALL_DATES,
    file: str = archive_service.ALL_FILES,
    measureId: int | None = None,
    status: str = "Все",
    numbers: str = "",
) -> Response:
    """CSV-экспорт выбранной выборки (BOM + «;»)."""
    filters = _filters(source, rtype, spc, msk, date, file, measureId, status)
    with db.make_session() as session:
        csv_text = archive_service.export_csv(session, filters, number_query=numbers)
    filename = f"Archive_Export_{spc if spc and spc != 'Все' else 'All'}.csv"
    return Response(
        content="\ufeff" + csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/archive/actions-log")
def actions_log(limit: int = Query(200, ge=1, le=1000)) -> dict:
    """Журнал действий пользователя в архиве (аналог Archive_ActionsLog.py)."""
    with db.make_session() as session:
        return archive_service.actions_log(session, limit)


@router.get("/archive/deleted-log")
def deleted_log(onlyActive: bool = True, limit: int = Query(200, ge=1, le=1000)) -> dict:
    """Журнал удалённых резонаторов (восстановимых)."""
    with db.make_session() as session:
        return archive_service.deleted_log(session, onlyActive, limit)


class DeleteRequest(BaseModel):
    ids: list[int] = Field(default_factory=list)


class RestoreRequest(BaseModel):
    logId: int


@router.post("/archive/delete")
def delete_rows(body: DeleteRequest, request: Request) -> dict:
    """Удаление выбранных записей со снимком JSON и записью в журнал."""
    with db.make_session() as session:
        try:
            return archive_service.delete_rows(session, body.ids, operator=_operator(request))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/archive/restore")
def restore_row(body: RestoreRequest, request: Request) -> dict:
    """Восстановление удалённой записи из снимка (логId строки журнала удалений)."""
    with db.make_session() as session:
        try:
            return archive_service.restore_deleted_row(
                session, body.logId, operator=_operator(request)
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
