"""Тесты сервиса подбора пар (issue #17): сверка с mathEngine.ts + API пула/сохранения."""

from __future__ import annotations

import json
import pathlib
from math import isclose

from fastapi.testclient import TestClient

REFERENCE_PATH = pathlib.Path(__file__).parent / "data" / "pairs_reference.json"


def _load_reference() -> dict:
    return json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))


def _norm_pool(pool: list[dict]) -> list[dict]:
    """Эталонный пул (JS) → сервисный формат: undefined-поля JS = None (NaN в критериях)."""
    out = []
    for p in pool:
        out.append(
            {
                "id": p["id"],
                "measureId": p.get("measureId"),
                "nNormalized": p.get("nNormalized"),
                "spc": p.get("spc"),
                "msk": p.get("msk"),
                "fValue": p.get("fValue"),
                "rValue": p.get("rValue"),
                "status": p.get("status", "free"),
            }
        )
    return out


def test_form_pairs_matches_mathengine_reference():
    """8 кейсов: пары и статистика совпадают с оригинальным formPairs mathEngine.ts."""
    from app.services.pairs_service import form_pairs

    reference = _load_reference()
    pool = _norm_pool(reference["pool"])
    for name, case in reference["cases"].items():
        opts = case["opts"]
        result = form_pairs(
            pool,
            opts["spec1"],
            opts["spec2"],
            use_f=opts["useF"],
            use_r=opts["useR"],
            max_ppm=opts["maxPpm"],
            max_ohm=opts["maxOhm"],
            max_pairs=opts["maxPairs"],
            target_delta_f=opts["targetDeltaF"],
            algorithm=opts["algorithm"],
        )
        assert result["stats"] == case["stats"], f"stats mismatch in case {name}"
        assert len(result["pairs"]) == len(case["pairs"]), f"pair count mismatch in {name}"
        for got, expected in zip(result["pairs"], case["pairs"], strict=False):
            for key, value in expected.items():
                if value is None:
                    assert got[key] is None, f"{name}.{key}: {got[key]} != None"
                elif isinstance(value, (int, float)) and not isinstance(value, bool):
                    assert got[key] is not None, f"{name}.{key} is None"
                    assert isclose(
                        float(got[key]), float(value), rel_tol=1e-9, abs_tol=1e-9
                    ), f"{name}.{key}: {got[key]} != {value}"
                else:
                    assert got[key] == value, f"{name}.{key}: {got[key]} != {value}"


def test_pool_add_idempotent(logged_client: TestClient):
    """Добавление замера в пул идемпотентно (48 строк CSV-партии)."""
    resp = logged_client.post("/api/pairs/pool/add", json={"measureId": 272999})
    assert resp.status_code == 200
    assert resp.json()["added"] == 48

    resp = logged_client.post("/api/pairs/pool/add", json={"measureId": 272999})
    assert resp.json()["added"] == 48

    pool = logged_client.get("/api/pairs/pool").json()
    assert pool["count"] == 48
    item = pool["pool"][0]
    assert item["spc"] == "Etalon"
    assert item["msk"] == "CSV-debug-mask"
    assert item["status"] == "free"
    assert item["nNormalized"] == item["nNormalized"].upper()


def test_form_save_and_reset_flow(logged_client: TestClient):
    """Полный сценарий: пул из двух замеров → подбор → сохранение → пул used → сброс."""
    # пул: два замера разных спецификаций с сопоставимыми частотами
    assert logged_client.post("/api/pairs/pool/add", json={"measureId": 272899}).json()["added"] == 22
    assert logged_client.post("/api/pairs/pool/add", json={"measureId": 272830}).json()["added"] == 22

    form = logged_client.post(
        "/api/pairs/form",
        json={
            "spec1": "РК-409-20М-А",
            "spec2": "РК-409-20М-Б",
            "useF": True,
            "useR": True,
            "maxPpm": 3.0,
            "maxOhm": 8.0,
            "maxPairs": 10,
            "targetDeltaF": 0.0,
            "algorithm": "min_diff",
        },
    )
    assert form.status_code == 200
    body = form.json()
    assert body["stats"]["spec1Count"] == 22
    assert body["stats"]["spec2Count"] == 22
    assert body["stats"]["candidates"] > 0
    pairs = body["pairs"]
    assert 0 < len(pairs) <= 10
    for p in pairs:
        assert p["spc1"] == "РК-409-20М-А" and p["spc2"] == "РК-409-20М-Б"
        assert abs(p["signedDeltaF"] - 0.0) < 3.0 + 1e-9  # targetDeltaF = 0
        assert p["deltaR"] <= 8.0 + 1e-9

    # сохранение: пары в БД, пул → used
    save = logged_client.post("/api/pairs/save", json={"pairs": pairs, "notes": "тест"})
    assert save.status_code == 200
    assert save.json()["saved"] == len(pairs)

    pool = logged_client.get("/api/pairs/pool").json()["pool"]
    used = [p for p in pool if p["status"] == "used"]
    assert len(used) == 2 * len(pairs)

    saved = logged_client.get("/api/pairs/saved").json()
    assert saved["count"] == len(pairs)
    first = saved["pairs"][0]
    assert first["n1"] and first["n2"] and first["createdBy"] == "ivanov_av"

    # журнал операций
    log = logged_client.get("/api/pairs/log").json()["entries"]
    assert any(e["operation"] == "pairs_save" for e in log)
    assert any(e["operation"] == "pool_add" for e in log)

    # повторный подбор с used-пулом — меньше свободных, после сброса — снова все
    reset = logged_client.post("/api/pairs/pool/reset-used")
    assert reset.json()["reset"] == 2 * len(pairs)
    pool = logged_client.get("/api/pairs/pool").json()["pool"]
    assert all(p["status"] == "free" for p in pool)

    # очистка пула (только free)
    cleared = logged_client.post("/api/pairs/pool/clear").json()
    assert cleared["deleted"] == 44
    assert logged_client.get("/api/pairs/pool").json()["count"] == 0


def test_form_requires_known_algorithm(logged_client: TestClient):
    resp = logged_client.post(
        "/api/pairs/form", json={"spec1": "A", "spec2": "B", "algorithm": "wrong"}
    )
    assert resp.status_code == 400


def test_form_empty_pool_error(logged_client: TestClient):
    """Пустой пул → error в статистике, пар нет (как в mathEngine.ts)."""
    resp = logged_client.post(
        "/api/pairs/form", json={"spec1": "A", "spec2": "B", "algorithm": "min_diff"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["pairs"] == []
    assert body["stats"]["error"] == "Нет свободных резонаторов в пуле"
