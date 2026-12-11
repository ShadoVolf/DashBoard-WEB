"""Тесты авторизации (issue #5): пароль, штрихкод, сессия, лимиты, фолбэк."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services import auth_service


def test_login_wrong_user(client: TestClient):
    assert client.post("/api/auth/login", json={"username": "nobody", "password": "123"}).status_code == 401


def test_login_wrong_password(client: TestClient):
    assert client.post("/api/auth/login", json={"username": "ivanov_av", "password": "nope"}).status_code == 401


def test_login_ok_and_me(client: TestClient):
    resp = client.post("/api/auth/login", json={"username": "ivanov_av", "password": "123"})
    assert resp.status_code == 200
    user = resp.json()["user"]
    assert user["name"] == "ivanov_av"
    assert user["displayName"] == "Иванов А. В."
    assert user["mode"] == "db"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "Инженер-технолог"


def test_login_by_barcode(client: TestClient):
    resp = client.post("/api/auth/login", json={"barcode": "10085"})
    assert resp.status_code == 200
    assert resp.json()["user"]["name"] == "petrova_es"
    # неверный штрихкод
    assert client.post("/api/auth/login", json={"barcode": "99999"}).status_code == 401


def test_logout(client: TestClient):
    client.post("/api/auth/login", json={"username": "ivanov_av", "password": "123"})
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_protected_requires_session(client: TestClient):
    assert client.get("/api/specs").status_code == 401
    assert client.get("/api/spec-log").status_code == 401
    assert client.post("/api/specs", json={"name": "X"}).status_code == 401


def test_login_rate_limit(client: TestClient, monkeypatch):
    monkeypatch.setattr(auth_service, "_login_attempts", {})
    for _ in range(8):
        client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    resp = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    assert resp.status_code == 429


def test_env_password_fallback(client: TestClient, monkeypatch):
    """При недоступной БД вход по WEB_UI_PASSWORD (паттерн RoketBot)."""
    from app.config import SETTINGS

    monkeypatch.setattr(SETTINGS, "web_ui_password", "secret123")

    def _boom(login: str):
        raise RuntimeError("БД недоступна (тест)")

    monkeypatch.setattr(auth_service, "_find_user", _boom)
    resp = client.post("/api/auth/login", json={"username": "", "password": "secret123"})
    assert resp.status_code == 200
    assert resp.json()["user"]["mode"] == "env"
    # неверный фолбэк-пароль
    assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
