"""Сервис встроенной документации (issue #22).

Порт DashBoard_New/Documentation: статьи из таблиц `documentation`,
картинки — из `documentation_image` (Placeholder + BLOB). В контенте статьи
место картинки задаётся маркером [[img:PLACEHOLDER]] — сервис отдаёт список
картинок статьи с URL, фронтенд подставляет <img>.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from ..models import Documentation, DocumentationImage

# Маркер картинки в контенте: [[img:logo]] / [[img:schema]]
IMG_MARKER_RE = re.compile(r"\[\[img:([A-Za-z0-9_\-\.]+)\]\]")


def _article_to_api(row: Documentation) -> dict:
    return {
        "id": row.id,
        "slug": row.slug,
        "section": row.section,
        "title": row.title,
        "sortOrder": row.sort_order or 0,
    }


def list_docs(session: Session, search: str = "") -> dict:
    """Список статей по разделам (дерево) с поиском по заголовку/разделу/тексту."""
    q = (search or "").strip()
    rows = session.query(Documentation).order_by(Documentation.sort_order, Documentation.id).all()
    if q:
        low = q.casefold()
        rows = [
            r for r in rows
            if low in (r.title or "").casefold()
            or low in (r.section or "").casefold()
            or low in (r.content or "").casefold()
        ]
    sections: dict[str, list[dict]] = {}
    for r in rows:
        sections.setdefault(r.section or "Общее", []).append(_article_to_api(r))
    tree = [
        {"section": name, "articles": arts, "count": len(arts)}
        for name, arts in sections.items()
    ]
    return {"count": len(rows), "sections": tree}


def get_article(session: Session, slug: str) -> dict:
    """Статья по slug: контент + картинки (placeholder → URL)."""
    row = session.query(Documentation).filter(Documentation.slug == slug).first()
    if row is None:
        raise ValueError(f"Статья {slug!r} не найдена")
    images = (
        session.query(DocumentationImage)
        .filter(DocumentationImage.doc_id == row.id)
        .order_by(DocumentationImage.id)
        .all()
    )
    image_meta = [
        {
            "placeholder": img.placeholder,
            "caption": img.caption or "",
            "mimeType": img.mime_type or "image/png",
            "url": f"/api/docs/image/{img.id}",
        }
        for img in images
    ]
    content = row.content or ""
    used = set(IMG_MARKER_RE.findall(content))
    return {
        "id": row.id,
        "slug": row.slug,
        "section": row.section,
        "title": row.title,
        "content": content,
        "sortOrder": row.sort_order or 0,
        "images": image_meta,
        "imagesUsed": sorted(used),
    }


def get_image(session: Session, image_id: int) -> dict:
    """Картинка по ID: (байты, mime, подпись)."""
    img = session.get(DocumentationImage, int(image_id))
    if img is None or img.data is None:
        raise ValueError(f"Картинка id={image_id} не найдена")
    return {
        "data": img.data,
        "mimeType": img.mime_type or "image/png",
        "caption": img.caption or "",
    }


def image_urls_for_content(images: list[dict]) -> dict[str, str]:
    """placeholder → URL (для подстановки маркеров на фронтенде)."""
    return {img["placeholder"]: img["url"] for img in images}
