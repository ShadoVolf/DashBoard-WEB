"""Схемы авторизации."""

from __future__ import annotations

from pydantic import BaseModel


class LoginRequest(BaseModel):
    """Вход: по логину+паролю либо по штрихкоду пропуска."""

    username: str | None = None
    password: str | None = None
    barcode: str | None = None
