"""REST-эндпоинты протоколов (issue #15): создание, архив, повторная выгрузка PDF."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import db
from ..services import protocol_service
from ..services.archive_service import parse_numbers_input

router = APIRouter(tags=["protocols"])


class CreateProtocolRequest(BaseModel):
    """Формирование протокола: МСК и/или номера/ID замера + реквизиты."""

    msk: str | None = None
    measureId: int | None = None
    numbers: str | None = None  # 'JN4450 | JN4450,JN4451 | JN4450-JN4460'
    spc: str | None = None
    psiType: str = "ПСИ"
    customer: str = ""
    dogovor: str = ""
    lotNumber: str = ""
    notes: str = ""


def _operator(request: Request) -> str:
    auth = getattr(request.state, "auth", None) or {}
    return auth.get("username", "") or "unknown"


@router.post("/protocols/create")
def create_protocol(body: CreateProtocolRequest, request: Request) -> dict:
    """Создание протокола: выборка → годные → psi_measure_protokol_id + снапшот → PDF."""
    numbers = parse_numbers_input(body.numbers or "")
    with db.make_session() as session:
        try:
            result = protocol_service.create_protocol(
                session,
                msk=(body.msk or None),
                numbers=numbers,
                measure_id=body.measureId,
                spc=(body.spc or None),
                psi_type=body.psiType,
                customer=body.customer,
                dogovor=body.dogovor,
                lot_number=body.lotNumber,
                notes=body.notes,
                operator=_operator(request),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@router.get("/protocols")
def list_protocols(
    msk: str | None = None,
    spc: str | None = None,
    psiType: str | None = None,
    numbers: str = "",
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    """Архив протоколов: реквизиты + текущее/общее количество строк снапшота."""
    numbers_list = parse_numbers_input(numbers or "")
    with db.make_session() as session:
        return protocol_service.list_protocols(
            session,
            msk=msk,
            spc=spc,
            psi_type=psiType,
            numbers=numbers_list,
            limit=limit,
        )


@router.get("/protocols/{pid}")
def get_protocol(pid: int) -> dict:
    """Заголовок протокола + строки снапшота + нормы (данные печатной формы)."""
    with db.make_session() as session:
        try:
            return protocol_service.get_protocol(session, pid)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/protocols/{pid}/pdf")
def protocol_pdf(pid: int) -> Response:
    """Повторная выгрузка PDF протокола (строки читаются из psi_protokol_archive)."""
    with db.make_session() as session:
        try:
            content = protocol_service.protocol_pdf_bytes(session, pid)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="protocol_{pid}.pdf"'},
    )
