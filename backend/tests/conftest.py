"""Общие фикстуры: приложение на временном SQLite-файле с dev-сидами."""

from __future__ import annotations

import os
import pathlib

# Значения окружения должны быть заданы ДО первого импорта app.config
os.environ["RUN_MIGRATIONS"] = "0"
os.environ["SEED_ON_START"] = "1"
os.environ.setdefault("WEB_UI_PASSWORD", "")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from app.config import SETTINGS  # noqa: E402
from app.main import app  # noqa: E402
from app.services import auth_service  # noqa: E402


@pytest.fixture()
def client(tmp_path: pathlib.Path) -> TestClient:
    """Клиент с изолированной БД (tmp-файл) и применёнными сидами."""
    auth_service._login_attempts.clear()
    db_url = f"sqlite:///{tmp_path}/test.db"
    original_url = SETTINGS.db_url
    SETTINGS.db_url = db_url
    db.reset_engine()
    with TestClient(app) as c:
        yield c
    SETTINGS.db_url = original_url
    db.reset_engine()


@pytest.fixture()
def logged_client(client: TestClient) -> TestClient:
    """Клиент после входа под dev-пользователем ivanov_av (пароль 123)."""
    resp = client.post("/api/auth/login", json={"username": "ivanov_av", "password": "123"})
    assert resp.status_code == 200, resp.text
    return client
