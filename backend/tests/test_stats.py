"""Тесты сервиса статистики через API (issue #9)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_describe_exact_math(logged_client: TestClient):
    """Ручной расчёт: mean/median/std/IQR-выбросы/годность."""
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 100.0]  # 100 — выброс
    resp = logged_client.post(
        "/api/stats/describe", json={"values": values, "lower": 0.0, "upper": 10.0, "clearAnomalies": True}
    )
    assert resp.status_code == 200
    body = resp.json()
    s = body["stats"]
    assert s["anomalCount"] == 1
    assert s["total"] == 9
    assert s["max"] == 9.0
    assert s["mean"] == 5.0
    assert s["median"] == 5.0
    assert abs(s["std"] - 2.7386127882583048) < 1e-9  # несмещённое СКО
    assert s["badCount"] == 0
    assert s["yieldPct"] == 100.0
    assert body["cleanedValues"] == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]

    # без очистки — 100 остаётся и бракуется верхней нормой
    resp = logged_client.post(
        "/api/stats/describe", json={"values": values, "lower": 0.0, "upper": 10.0, "clearAnomalies": False}
    )
    s = resp.json()["stats"]
    assert s["total"] == 10
    assert s["badCount"] == 1
    assert s["yieldPct"] == 90.0


def test_seeded_batches_meta(logged_client: TestClient):
    """Партии МСК для фильтра: дата, количество, слоты (из сидов)."""
    resp = logged_client.get("/api/measurements/batches", params={"spc": "Etalon"})
    assert resp.status_code == 200
    batches = resp.json()["batches"]
    by_msk = {b["msk"]: b for b in batches}
    assert by_msk["826-88*"]["count"] == 48
    assert set(by_msk["826-88*"]["slots"]) == {2, 5}
    assert by_msk["CSV-debug-mask"]["count"] == 48
    assert by_msk["CSV-debug-mask"]["slots"] == [5]


def test_summary_by_slots(logged_client: TestClient):
    """Сводка по слотам: группы, метрики, KDE-кривые."""
    resp = logged_client.post(
        "/api/stats/summary",
        json={
            "spc": "Etalon",
            "msks": ["826-88*", "826-89*"],
            "slotIds": [5],
            "param": "Fr",
            "lower": -10.0,
            "upper": 10.0,
            "clearAnomalies": True,
            "mode": "slots",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["param"] == "Fr" and body["unit"] == "ppm"
    assert body["count"] >= 1
    for g in body["groups"]:
        assert g["kde"]["n"] == 160
        assert len(g["kde"]["xs"]) == len(g["kde"]["ys"]) == g["kde"]["n"]
        assert g["stats"]["total"] > 0
        assert 0.0 <= g["stats"]["yieldPct"] <= 100.0


def test_summary_by_msk_with_detail_slot(logged_client: TestClient):
    resp = logged_client.post(
        "/api/stats/summary",
        json={
            "spc": "Etalon",
            "msks": ["826-88*", "826-89*"],
            "param": "R",
            "mode": "msk",
            "mskDetailSlot": 5,
            "lower": 0.5,
            "upper": 5.0,
        },
    )
    body = resp.json()
    labels = [g["label"] for g in body["groups"]]
    assert labels == ["826-88*", "826-89*"]
    # у 826-88* только ПСИ-слот на spec Etalon с R 24 шт
    assert body["groups"][0]["stats"]["total"] == 24


def test_summary_unknown_param_400(logged_client: TestClient):
    resp = logged_client.post("/api/stats/summary", json={"param": "XXX"})
    assert resp.status_code == 400


def test_export_csv(logged_client: TestClient):
    resp = logged_client.get(
        "/api/stats/export.csv",
        params={"spc": "Etalon", "msks": "826-88*,826-89*", "param": "Fr", "mode": "slots"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    text = resp.content.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].split(";")[0] == "Замер/МСК"
    assert len(lines) >= 2
    # данные идут после BOM, разделитель «;»
    assert "ПСИ" in "".join(lines[1:]) or "После настройки" in "".join(lines[1:])
