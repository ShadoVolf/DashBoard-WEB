"""Тесты сервиса спецификаций через API (issue #7): CRUD, клон, корзина, журнал."""

from __future__ import annotations

from fastapi.testclient import TestClient

NEW_SPEC = {
    "name": "РК507-98.415М-220",
    "nameR": "РК507",
    "spcCode": "SPC-507",
    "nominal": "98.415 МГц",
    "nominalHz": 98_415_000,
    "profile": "ПСИ -60..+85 (шаг 5°C)",
    "loadType": "Нагрузочный (FL)",
    "loadValuePf": 12,
    "tu": "АДЯИ.433510.001ТУ",
    "corpus": "HC-49U / БМ",
    "powerUw": 100,
    "garmonica": 1,
    "tNastr": 25,
    "tMinLimit": -60,
    "tMaxLimit": 85,
    "polyDegree": 3,
    "norms": {
        "Fr": {"min": -10, "max": 10, "use": True, "code": "F01"},
        "R": {"min": 1.0, "max": 12.0, "use": True, "code": "R01"},
        "C0": {"min": None, "max": 7.0, "use": True, "code": "C01"},
    },
    "bdSave": True,
    "printProtocol": True,
}


def _get(client: TestClient, name: str) -> dict:
    return client.get(f"/api/specs/{name}").json()["spec"]


def test_seeded_specs_listed(logged_client: TestClient):
    data = logged_client.get("/api/specs").json()
    names = [s["name"] for s in data["specs"]]
    assert data["count"] >= 5
    assert "Etalon" in names
    assert "РК-320-РТ-10М" in names


def test_search_normalizes_separators(logged_client: TestClient):
    # «рк409» находит «РК-409-20М-А» и «РК-409-20М-Б» (разделители/регистр игнорируются)
    assert logged_client.get("/api/specs", params={"search": "рк409"}).json()["count"] == 2
    assert logged_client.get("/api/specs", params={"search": "etalon"}).json()["count"] == 1


def test_get_by_fuzzy_name(logged_client: TestClient):
    # кириллица + запятая вместо точки — сценарий spec_resolver из RoketBot
    logged_client.post("/api/specs", json=NEW_SPEC)
    resp = logged_client.get("/api/specs/рк507-98,415м-220")
    assert resp.status_code == 200
    assert resp.json()["spec"]["name"] == "РК507-98.415М-220"


def test_create_get_update_log(logged_client: TestClient):
    resp = logged_client.post("/api/specs", json=NEW_SPEC)
    assert resp.status_code == 200
    spec = resp.json()["spec"]
    assert spec["norms"]["Fr"]["min"] == -10
    assert spec["norms"]["C0"]["min"] is None  # «не задана» → NULL (аналог "no")

    # обновление: diff попадает в журнал
    payload = dict(NEW_SPEC)
    payload["tu"] = "НОВОЕ ТУ"
    payload["norms"] = dict(NEW_SPEC["norms"], Fr={"min": -8, "max": 8, "use": True, "code": "F01"})
    resp = logged_client.put(f"/api/specs/{spec['name']}", json=payload)
    assert resp.status_code == 200
    changes = resp.json()["changes"]
    assert "НОВОЕ ТУ" in changes and "Fr" in changes

    log = logged_client.get("/api/spec-log").json()["log"]
    assert log[0]["action"] == "UPDATE"
    assert log[0]["userLogin"] == "ivanov_av"


def test_create_duplicate_names(logged_client: TestClient):
    assert logged_client.post("/api/specs", json=NEW_SPEC).status_code == 200
    # точный дубликат
    r = logged_client.post("/api/specs", json=NEW_SPEC)
    assert r.status_code == 400
    assert "уже существует" in r.json()["detail"]
    # совпадение без учёта разделителей/регистра
    r = logged_client.post("/api/specs", json=dict(NEW_SPEC, name="рк507-98,415м-220"))
    assert r.status_code == 400


def test_clone_creates_copy(logged_client: TestClient):
    logged_client.post("/api/specs", json=NEW_SPEC)
    resp = logged_client.post(
        "/api/specs/РК507-98.415М-220/clone", json={"new_name": "РК507-КОПИЯ"}
    )
    assert resp.status_code == 200
    copy = _get(logged_client, "РК507-КОПИЯ")
    assert copy["nominalHz"] == NEW_SPEC["nominalHz"]
    assert copy["norms"]["Fr"]["min"] == -10  # нормы скопированы
    # в журнале CREATE с пометкой «копия»
    log = logged_client.get("/api/spec-log", params={"spec": "РК507-КОПИЯ"}).json()["log"]
    assert log[0]["action"] == "CREATE" and "копия" in log[0]["changes"]


def test_trash_and_restore(logged_client: TestClient):
    logged_client.post("/api/specs", json=NEW_SPEC)
    # в корзину
    assert logged_client.delete("/api/specs/РК507-98.415М-220").status_code == 200
    data = logged_client.get("/api/specs").json()
    assert "РК507-98.415М-220" not in [s["name"] for s in data["specs"]]
    trash = logged_client.get("/api/specs", params={"trash": True}).json()
    assert "РК507-98.415М-220" in [s["name"] for s in trash["specs"]]
    # повторное удаление запрещено
    assert logged_client.delete("/api/specs/РК507-98.415М-220").status_code == 400
    # восстановление
    assert logged_client.post("/api/specs/РК507-98.415М-220/restore").status_code == 200
    assert logged_client.get("/api/specs/РК507-98.415М-220").status_code == 200
    log = logged_client.get("/api/spec-log").json()["log"]
    actions = [e["action"] for e in log[:3]]
    assert "RESTORE" in actions and "DELETE" in actions
