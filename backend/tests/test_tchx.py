"""Тесты ТЧХ-эндпоинтов (issue #11): списки, кривые, анализ."""

from __future__ import annotations

import math

from fastapi.testclient import TestClient


def _poly3(x: float) -> float:
    """Чистая кубика: коэффициенты [0.000097, -0.0075, -0.42, 0.4]."""
    return 0.000097 * x**3 - 0.0075 * x**2 - 0.42 * x + 0.4


def test_resonators_list_and_filters(logged_client: TestClient):
    resp = logged_client.get("/api/tchx/resonators", params={"spc": "Etalon", "msk": "CSV-debug-mask"})
    body = resp.json()
    assert resp.status_code == 200
    assert body["count"] == 48
    row = body["resonators"][0]
    assert row["nRaw"] == "ET-001"
    assert row["msk"] == "CSV-debug-mask"
    assert row["slotName"] == "ПСИ" and row["slotId"] == 5
    assert row["source"] == "Основная"
    # реальные значения из CSV (строка 0: F=2.665953, R=2.640132)
    assert abs(row["Fr"] - 2.666) < 1e-3
    assert abs(row["R"] - 2.640) < 1e-3

    # фильтр источника: архивная партия РК-320-РТ
    resp = logged_client.get("/api/tchx/resonators", params={"source": "Архивная"})
    body = resp.json()
    assert body["count"] == 16
    assert all(r["source"] == "Архивная" for r in body["resonators"])


def test_curves_from_db(logged_client: TestClient):
    ids = logged_client.get("/api/tchx/resonators", params={"spc": "Etalon", "msk": "CSV-debug-mask"}).json()
    rid = ids["resonators"][0]["id"]
    resp = logged_client.get("/api/tchx/curves", params={"ids": rid, "param": "fPpm"})
    curve = resp.json()["curves"][str(rid)]
    assert len(curve) == 30
    assert curve[0][0] == -60 and curve[-1][0] == 85

    resp = logged_client.get("/api/tchx/curves", params={"ids": rid, "param": "XXX"})
    assert resp.status_code == 400


def test_analyze_exact_polynomial(logged_client: TestClient):
    """МНК на точных данных кубики восстанавливает коэффициенты точно."""
    points = [[t, round(_poly3(t), 9)] for t in range(-60, 90, 5)]
    resp = logged_client.post(
        "/api/tchx/analyze",
        json={"curves": [{"id": 1, "points": points}], "degree": 3, "a": -60, "b": 85},
    )
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    expected = [0.000097, -0.0075, -0.42, 0.4]
    for got, want in zip(result["coeffs"], expected, strict=False):
        assert math.isclose(got, want, rel_tol=1e-7, abs_tol=1e-9)
    # идеальный полином: монотонность и скачки ~0
    assert abs(result["mono"]["delta"]) < 1e-6
    assert abs(result["jumps"]["jumpPlus"]) < 1e-6 and abs(result["jumps"]["jumpMinus"]) < 1e-6
    # аппроксимация покрывает весь диапазон
    assert result["approx"][0][0] == -60 and result["approx"][-1][0] == 85
    assert len(result["approx"]) >= 100


def test_analyze_detects_jump_and_extremum(logged_client: TestClient):
    """Скачок +1.85 в T=10 обнаруживается; парабола с минимумом в 55 даёт Tmin."""
    points = [[t, _poly3(t) + (1.85 if t == 10 else 0)] for t in range(-60, 90, 5)]
    resp = logged_client.post(
        "/api/tchx/analyze", json={"curves": [{"id": 1, "points": points}], "degree": 3}
    )
    res = resp.json()["results"][0]
    assert res["jumps"]["tPlus"] == 10
    assert res["jumps"]["jumpPlus"] > 1.0

    parabola = [[t, 0.02 * (t - 55) ** 2 - 8] for t in range(-60, 90, 5)]
    resp = logged_client.post(
        "/api/tchx/analyze", json={"curves": [{"id": 2, "points": parabola}], "degree": 4}
    )
    res = resp.json()["results"][0]
    assert res["extremes"]["tMin"] == 55
    assert res["extremes"]["tMax"] is None


def test_analyze_loads_curves_from_db(logged_client: TestClient):
    """Анализ по id резонатора: кривая подтягивается из psidatatemp."""
    ids = logged_client.get("/api/tchx/resonators", params={"spc": "Etalon", "msk": "CSV-debug-mask"}).json()
    rid = ids["resonators"][0]["id"]
    resp = logged_client.post(
        "/api/tchx/analyze", json={"curves": [{"id": rid}], "degree": 3, "param": "fPpm"}
    )
    assert resp.status_code == 200
    res = resp.json()["results"][0]
    assert res["nPoints"] == 30
    assert len(res["coeffs"]) == 4


def test_analyze_multiple_curves(logged_client: TestClient):
    ids = logged_client.get("/api/tchx/resonators", params={"msk": "CSV-debug-mask"}).json()["resonators"]
    curves = [{"id": r["id"]} for r in ids[:6]]
    resp = logged_client.post("/api/tchx/analyze", json={"curves": curves, "degree": 3})
    results = resp.json()["results"]
    assert len(results) == 6
    assert all(r["nPoints"] == 30 for r in results)
