"""Health-check эндпоинт (публичный)."""

from __future__ import annotations

from fastapi import APIRouter

from .. import db
from ..config import SETTINGS

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Живость приложения + состояние БД (паттерн RoketBot webapp.py /api/health)."""
    return {
        "ok": True,
        "app": "DashBoard-WEB",
        "version": SETTINGS.app_version,
        "db": db.db_status(),
    }
