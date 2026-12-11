"""Тесты /api/health (issue #2)."""

from __future__ import annotations


def test_health_public(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["app"] == "DashBoard-WEB"
    assert data["db"]["driver"] == "sqlite"
    assert data["db"]["connected"] is True


def test_health_lists_active_driver(client):
    data = client.get("/api/health").json()
    # SQLite-фолбэк активен: путь указывает на data/
    assert "dashboard" in data["db"]["target"] or "test" in data["db"]["target"]
