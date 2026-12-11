"""Тесты сервисов измерений (issue #19): Ч3-85/6, РТ-стенд, виртуальный замер, профили.

Сверка расчётного движка с эталоном mathEngine.ts (dasboard_ts) —
tools/gen_measure_reference.mjs; остальные сценарии — через REST API.
"""

from __future__ import annotations

import json
import math
import pathlib

import pytest

from app.services import measure_engine as eng
from app.services import measure_service

DATA = pathlib.Path(__file__).parent / "data" / "measure_reference.json"

pytestmark = pytest.mark.skipif(not DATA.exists(), reason="measure_reference.json не сгенерирован")


@pytest.fixture(scope="module")
def ref() -> dict:
    return json.loads(DATA.read_text())


def _close(a: float, b: float, tol: float = 1e-9) -> bool:
    return math.isclose(float(a), float(b), rel_tol=tol, abs_tol=tol)


def _assert_list_close(py_list, js_list, tol: float = 1e-9):
    assert len(py_list) == len(js_list), f"len {len(py_list)} != {len(js_list)}"
    for i, (a, b) in enumerate(zip(py_list, js_list, strict=False)):
        assert _close(a, b, tol), f"[{i}] {a} != {b}"


# --- Сверка порта с mathEngine.ts -----------------------------------------


def test_to_ppm_reference(ref):
    assert _close(eng.to_ppm(10_000_000, 10_000_000), ref["cases"]["toPpm_10000000"])
    assert _close(eng.to_ppm(10_000_045.3, 10_000_000), ref["cases"]["toPpm_10000045.3"])
    assert _close(eng.to_ppm(9_999_980.5, 10_000_000), ref["cases"]["toPpm_9999980.5"])
    assert _close(eng.to_ppm(0, 10_000_000), ref["cases"]["toPpm_0"])


def test_residuals_reference(ref):
    for name in ("drift", "sine", "short", "csv"):
        for window in (15, 21):
            for deg in (2, 3):
                key = f"residuals_{name}_w{window}_d{deg}"
                py = eng.calc_residuals_ppm(_series(ref, name), ref["nominal"], window, deg)
                _assert_list_close(py, ref["cases"][key])


def test_monotonicity_reference(ref):
    for name in ("drift", "sine", "csv"):
        for window in (15, 21):
            for deg in (2, 3):
                key = f"mono_{name}_w{window}_d{deg}"
                assert _close(
                    eng.calc_monotonicity_ppm(_series(ref, name), ref["nominal"], window, deg),
                    ref["cases"][key],
                )


def test_outliers_reference(ref):
    for name in ("drift", "sine", "short", "csv"):
        for threshold in (1.0, 20.0):
            key = f"outliers_{name}_t{threshold:g}"  # JS String(1.0) → "1"
            assert _close(
                eng.calc_outliers(_series(ref, name), ref["nominal"], threshold, 15, 2),
                ref["cases"][key],
            )


def test_zero_nominal_zero_residuals(ref):
    """Номинал 0 → все невязки нулевые (порт to_ppm)."""
    py = eng.calc_residuals_ppm(_series(ref, "drift"), 0, 15, 2)
    assert py == ref["cases"]["residuals_zero_nominal"] == [0.0] * 40


def _series(ref: dict, name: str) -> list[float]:
    """Серия отсчётов из эталона (генератор сохраняет их в reference.series)."""
    return ref["series"][name]


# --- REST API ---------------------------------------------------------------


class TestFreqApi:
    def test_simulate_and_analyze(self, logged_client):
        sim = logged_client.post(
            "/api/measure/freq/simulate", json={"nominalHz": 10_000_000, "count": 40, "seed": 42}
        )
        assert sim.status_code == 200, sim.text
        samples = sim.json()["samples"]
        assert len(samples) == 40

        resp = logged_client.post(
            "/api/measure/freq/analyze",
            json={"samples": samples, "nominalHz": 10_000_000, "thresholdPpm": 1.0},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["count"] == 40
        assert len(data["ppm"]) == len(data["residualsPpm"]) == len(data["table"]) == 40
        # глитч на 23-м отсчёте — выброс больше порога
        assert data["outlierCount"] >= 1
        assert data["outlierPpm"] > 1.0
        assert data["monotonicityPpm"] > 0
        acc = data["acceptance"]
        assert acc["inPpmRange"] is True  # финал кривой — в пределах ±100 ppm
        assert acc["outliersOk"] is False

    def test_analyze_empty(self, logged_client):
        resp = logged_client.post("/api/measure/freq/analyze", json={"samples": []})
        assert resp.status_code == 400

    def test_config(self, logged_client):
        resp = logged_client.get("/api/measure/freq/config")
        assert resp.status_code == 200
        cfg = resp.json()
        assert cfg["acceptance"]["maxPpm"] == 100.0
        assert cfg["acceptance"]["maxMonotonicityPpm"] == 50.0
        assert cfg["device"]["gateTime"] == 0.1


class TestRtApi:
    def test_params(self, logged_client):
        resp = logged_client.get("/api/measure/rt/params", params={"spec": "РК-320-РТ-10М"})
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["hasRt"] is True
        assert data["params"]["iMax"] == 420
        assert data["params"]["iUst"] == 145
        assert data["params"]["uUst1"] == 12.0
        assert data["params"]["dfTime1Ppm"] == 0.08

    def test_params_not_found(self, logged_client):
        resp = logged_client.get("/api/measure/rt/params", params={"spec": "нет такой"})
        assert resp.status_code == 404

    def test_run(self, logged_client):
        resp = logged_client.post(
            "/api/measure/rt/run", json={"spec": "РК-320-РТ-10М", "durationMin": 30}
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        points = data["points"]
        assert len(points) == 61  # 0..30 с шагом 0.5
        assert points[0]["iMa"] == pytest.approx(420.0, abs=0.5)  # старт с Imax
        assert points[-1]["iMa"] == pytest.approx(145.0, abs=2.0)  # спад к Iуст
        # уход частоты стабилизируется к dfTime1Ppm спецификации
        assert points[-1]["dfPpm"] == pytest.approx(0.08, abs=0.3)
        assert data["stableMin"] is not None


class TestVirtualApi:
    def test_settings(self, logged_client):
        resp = logged_client.get("/api/measure/virtual/settings")
        assert resp.status_code == 200
        v = resp.json()["variance"]
        assert v["maxDeltaPercent"] == pytest.approx(0.8)
        assert v["preserveStatus"] is True
        assert v["maxAttempts"] == 64

    def test_create(self, logged_client):
        resp = logged_client.post(
            "/api/measure/virtual/create",
            json={"spc": "Etalon", "msk": "VIRT-TEST-01", "count": 5},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["ok"] is True and data["count"] == 5
        assert data["stats"]["total"] == 5

        # строки видны как «Временная» с кривыми ТЧХ (клонированные)
        rows = logged_client.get("/api/tchx/resonators", params={"msk": "VIRT-TEST-01"})
        body = rows.json()
        assert body["count"] == 5
        assert all(r["source"] == "Временная" for r in body["resonators"])
        ids = [r["id"] for r in body["resonators"]]
        curves = logged_client.get("/api/tchx/curves", params={"ids": ",".join(map(str, ids))}).json()
        assert any(len(pts) > 0 for pts in curves["curves"].values())

        # повторная генерация с тем же МСК отклоняется
        dup = logged_client.post(
            "/api/measure/virtual/create", json={"spc": "Etalon", "msk": "VIRT-TEST-01", "count": 3}
        )
        assert dup.status_code == 400

    def test_create_unknown_spec(self, logged_client):
        resp = logged_client.post(
            "/api/measure/virtual/create", json={"spc": "нет такой", "msk": "VIRT-X", "count": 3}
        )
        assert resp.status_code == 400


class TestTempApi:
    def test_profiles(self, logged_client):
        resp = logged_client.get("/api/measure/temp/profiles")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 4
        first = data["profiles"][0]
        assert first["name"] == "ПСИ -60..+85 (шаг 5°C)"
        assert first["points"][0] == -60 and first["points"][-1] == 85

    def test_correct_real_curve(self, logged_client):
        # первый резонатор сидовой партии 272909 (кривая ТЧХ есть)
        rows = logged_client.get("/api/tchx/resonators", params={"msk": "826-88*"}).json()
        row = rows["resonators"][0]
        resp = logged_client.post(
            "/api/measure/temp/correct",
            json={"measureId": row["measureId"], "n": row["nRaw"]},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert len(data["temps"]) == len(data["values"]) == len(data["corrected"])
        assert data["degree"] == 3  # для F — 3-я степень (logic.py)
        assert data["threshold"] is not None

    def test_correct_not_found(self, logged_client):
        resp = logged_client.post(
            "/api/measure/temp/correct", json={"measureId": 999999, "n": "XX-999"}
        )
        assert resp.status_code == 404

    def test_mad_and_regression_unit(self):
        """Порт _mad_threshold/regression_replace: инъекция выброса в кривую."""
        temps = [float(t) for t in range(-60, 90, 5)]
        values = [0.5 - 0.01 * t for t in temps]
        values[10] += 25.0  # грубый выброс
        med, sigma, thr = measure_service._mad_threshold(values)
        assert med == pytest.approx(values[0], abs=2.0)
        assert thr is not None and thr > 0
        bad = [False] * len(values)
        bad[10] = abs(values[10] - med) > thr
        assert bad[10] is True
        corrected = measure_service.regression_replace(temps, values, bad, degree=3)
        assert corrected[10] == pytest.approx(values[9], abs=1.5)  # выброс заменён полиномом

        # маркер 100000.0 распознаётся как выброс всегда
        v2 = list(values)
        v2[3] = measure_service.OUTLIER_MARKER
        bad2 = [v == measure_service.OUTLIER_MARKER for v in v2]
        corrected2 = measure_service.regression_replace(temps, v2, bad2, degree=2)
        assert abs(corrected2[3] - v2[2]) < 5.0


class TestElecApi:
    def test_sessions(self, logged_client):
        resp = logged_client.get("/api/measure/elec/sessions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] >= 10
        s = data["sessions"][0]
        assert set(s) >= {"measureId", "spc", "msk", "date", "slotName", "machine", "total", "pass"}
        assert s["machine"] in ("KH7700", "TCH2200", "Saunders 250B")
        assert all(sx["pass"] <= sx["total"] for sx in data["sessions"])
