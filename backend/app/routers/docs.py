"""REST-эндпоинты документации (issue #22): список, статья, картинки."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from .. import db
from ..services import docs_service

router = APIRouter(tags=["docs"])


@router.get("/docs")
def list_docs(search: str = Query("", description="поиск по заголовку/разделу/тексту")) -> dict:
    """Дерево разделов со статьями."""
    with db.make_session() as session:
        return docs_service.list_docs(session, search)


@router.get("/docs/image/{image_id}")
def get_image(image_id: int) -> Response:
    """Байты картинки (documentation_image.Data)."""
    with db.make_session() as session:
        try:
            img = docs_service.get_image(session, image_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=img["data"],
        media_type=img["mimeType"],
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/docs/{slug:path}")
def get_article(slug: str) -> dict:
    """Статья по slug (слаг содержит «/»: dashboard/overview): контент + картинки."""
    with db.make_session() as session:
        try:
            return docs_service.get_article(session, slug)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
