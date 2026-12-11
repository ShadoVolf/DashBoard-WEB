"""Сверка порта math_engine.py с эталоном mathEngine.ts (issue #11).

Эталон сгенерирован оригинальным mathEngine.ts через node
(backend/tools/gen_tchx_reference.mjs) на общем наборе:
синтетическая ТЧХ строки 0 debug_data_before_mask.csv + реальные скаляры CSV.
"""

from __future__ import annotations

import json
import math
import pathlib

import pytest

from app.services import math_engine as me

DATA = pathlib.Path(__file__).parent / "data" / "tchx_reference.json"


@pytest.fixture(scope="module")
def ref() -> dict:
    return json.loads(DATA.read_text())


def _close(a, b, tol=1e-9):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if a == b:
        return True
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


def _assert_list_close(py_list, js_list, tol=1e-9):
    assert len(py_list) == len(js_list), f"len {len(py_list)} != {len(js_list)}"
    for i, (a, b) in enumerate(zip(py_list, js_list, strict=False)):
        assert _close(float(a), float(b), tol), f"[{i}] {a} != {b}"


def test_reference_exists(ref):
    assert len(ref["cases"]) >= 40
    assert len(ref["csv"]["frVals"]) == 48


# --- МНК-полином (полифит) ---


@pytest.mark.parametrize("deg", [2, 3, 4, 5])
def test_polyfit_curve0_matches_ts(ref, deg):
    xs = [p[0] for p in ref["curve0"]]
    ys = [p[1] for p in ref["curve0"]]
    _assert_list_close(me.poly_fit(xs, ys, deg), ref["cases"][f"polyfit_curve0_{deg}"])


@pytest.mark.parametrize("deg", [2, 3, 4, 5])
def test_polyfit_jump_curve_matches_ts(ref, deg):
    xs = [p[0] for p in ref["curveJump"]]
    ys = [p[1] for p in ref["curveJump"]]
    _assert_list_close(me.poly_fit(xs, ys, deg), ref["cases"][f"polyfit_curveJ_{deg}"])


def test_polyval_matches_ts(ref):
    xs = [p[0] for p in ref["curve0"]]
    ys = [p[1] for p in ref["curve0"]]
    coeffs = me.poly_fit(xs, ys, 3)
    _assert_list_close([me.poly_val(coeffs, x) for x in xs], ref["cases"]["polyval_at"])


def test_polyder_matches_ts(ref):
    xs = [p[0] for p in ref["curve0"]]
    ys = [p[1] for p in ref["curve0"]]
    _assert_list_close(me.poly_der(me.poly_fit(xs, ys, 3)), ref["cases"]["polyder_curve0_3"])


# --- Монотонность и скачки ---


@pytest.mark.parametrize("deg,excl", [(2, True), (3, True), (3, False), (4, True), (5, True)])
def test_monotonicity_matches_ts(ref, deg, excl):
    key = f"mono_jump_{deg}_{str(excl).lower()}"
    xs = [p[0] for p in ref["curveJump"]]
    ys = [p[1] for p in ref["curveJump"]]
    m = me.monotonicity(xs, ys, -60, 85, deg, excl)
    expected = ref["cases"][key]
    assert _close(m.delta, expected["delta"])
    assert m.t_at_max == expected["tAtMax"]


@pytest.mark.parametrize("deg,excl", [(2, True), (3, True), (3, False), (4, True), (5, True)])
def test_jumps_matches_ts(ref, deg, excl):
    key = f"jumps_jump_{deg}_{str(excl).lower()}"
    xs = [p[0] for p in ref["curveJump"]]
    ys = [p[1] for p in ref["curveJump"]]
    j = me.jumps(xs, ys, -60, 85, deg, excl)
    e = ref["cases"][key]
    assert _close(j.jump_plus, e["jumpPlus"])
    assert j.t_plus == e["tPlus"]
    assert _close(j.jump_minus, e["jumpMinus"])
    assert j.t_minus == e["tMinus"]


@pytest.mark.parametrize("deg,excl", [(2, True), (3, True), (4, True), (5, True)])
def test_monotonicity_clean_curve_matches_ts(ref, deg, excl):
    key = f"mono_curve0_{deg}_{str(excl).lower()}"
    xs = [p[0] for p in ref["curve0"]]
    ys = [p[1] for p in ref["curve0"]]
    m = me.monotonicity(xs, ys, -60, 85, deg, excl)
    expected = ref["cases"][key]
    assert _close(m.delta, expected["delta"])
    assert m.t_at_max == expected["tAtMax"]


@pytest.mark.parametrize("deg,excl", [(2, True), (3, True), (4, True), (5, True)])
def test_jumps_clean_curve_matches_ts(ref, deg, excl):
    key = f"jumps_curve0_{deg}_{str(excl).lower()}"
    xs = [p[0] for p in ref["curve0"]]
    ys = [p[1] for p in ref["curve0"]]
    j = me.jumps(xs, ys, -60, 85, deg, excl)
    e = ref["cases"][key]
    assert _close(j.jump_plus, e["jumpPlus"])
    assert _close(j.jump_minus, e["jumpMinus"])


# --- Экстремумы ---


@pytest.mark.parametrize("step", [0.05, 0.25])
def test_extremes_matches_ts(ref, step):
    xs = [p[0] for p in ref["curveExt"]]
    ys = [p[1] for p in ref["curveExt"]]
    ext = me.extremes(me.poly_fit(xs, ys, 4), -60, 85, step)
    e = ref["cases"][f"extremes_curveExt_{step}"]
    assert ext.t_max == e["tMax"]
    assert ext.t_min == e["tMin"]


@pytest.mark.parametrize("step", [0.05, 0.25])
def test_extremes_curve0_matches_ts(ref, step):
    xs = [p[0] for p in ref["curve0"]]
    ys = [p[1] for p in ref["curve0"]]
    ext = me.extremes(me.poly_fit(xs, ys, 3), -60, 85, step)
    e = ref["cases"][f"extremes_curve0_{step}"]
    assert ext.t_max == e["tMax"]
    assert ext.t_min == e["tMin"]


# --- Статистика слота и KDE ---


@pytest.mark.parametrize("param", ["Fr", "R", "Q"])
@pytest.mark.parametrize("clear", [True, False])
def test_slot_stats_matches_ts(ref, param, clear):
    key = f"slotstats_{param}_{str(clear).lower()}"
    vals = ref["csv"][f"{param.lower()}Vals" if param != "Fr" else "frVals"]
    norms = {"Fr": (-10, 10), "R": (0.5, 5), "Q": (55, 160)}[param]
    result = me.compute_slot_stats(vals, norms[0], norms[1], clear)
    e = ref["cases"][key]["stats"]
    for py, js in [
        (result.stats.max, e["max"]),
        (result.stats.min, e["min"]),
        (result.stats.mean, e["mean"]),
        (result.stats.median, e["median"]),
        (result.stats.std, e["std"]),
    ]:
        assert _close(py, js), f"{py} != {js}"
    assert result.stats.anomal_count == e["anomalCount"]
    assert result.stats.bad_count == e["badCount"]
    assert result.stats.total == e["total"]
    assert _close(result.stats.yield_pct, e["yieldPct"])
    assert len(result.cleaned_values) == ref["cases"][key]["nCleaned"]


@pytest.mark.parametrize("param", ["Fr", "R", "Q"])
def test_kde_matches_ts(ref, param):
    key = f"kde_{param}"
    vals = ref["csv"]["frVals" if param == "Fr" else f"{param.lower()}Vals"]
    norms = {"Fr": (-10, 10), "R": (0.5, 5), "Q": (55, 160)}[param]
    cleaned = me.compute_slot_stats(vals, norms[0], norms[1], True).cleaned_values
    kde = me.gaussian_kde(cleaned, 160)
    e = ref["cases"][key]
    assert kde.xs == e["n"] * [] or len(kde.xs) == e["n"]
    _assert_list_close(kde.xs, e["xs"])
    _assert_list_close(kde.ys, e["ys"], tol=1e-8)


def test_quantile_matches_ts_quantile_sorted():
    # линейная интерполяция как в mathEngine.quantileSorted
    s = [1.0, 2.0, 3.0, 4.0]
    assert me.quantile_sorted(s, 0.25) == 1.75
    assert me.quantile_sorted(s, 0.5) == 2.5
    assert me.quantile_sorted(s, 1.0) == 4.0
    assert me.quantile_sorted([], 0.5) == 0.0
