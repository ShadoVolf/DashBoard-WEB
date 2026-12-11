"""Сервис анализа ТЧХ — API-обёртка мат-движка (issue #11).

Аппроксимация МНК-полиномом 2–5, монотонность, Jump+/Jump−, экстремумы Tmax/Tmin
по всем параметрам ТЧХ. Расчёт — math_engine (порт mathEngine.ts, сверен тестами).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from . import math_engine
from .measurement_service import CURVE_PARAM_COLUMNS, get_curves


def analyze(
    session: Session | None,
    curves: list[dict],
    degree: int = 3,
    a_bound: float = -60.0,
    b_bound: float = 85.0,
    exclude_edges: bool = True,
    approx_step: float = 1.0,
    param: str = "fPpm",
) -> dict:
    """Расчёт метрик для набора кривых.

    curves: [{"id": int|None, "points": [[temp, value], ...]}, ...].
    Точки могут приходить напрямую либо загружаться из БД по id резонатора
    (тогда session обязателен).
    """
    if str(degree) not in ("2", "3", "4", "5"):
        degree = max(2, min(5, int(degree)))

    # Загрузка кривых из БД для переданных id без точек
    need_ids = [c["id"] for c in curves if not c.get("points") and c.get("id") is not None]
    db_curves: dict[str, list[list[float]]] = {}
    if need_ids:
        if session is None:
            raise ValueError("Для загрузки кривых по id требуется сессия БД")
        if param not in CURVE_PARAM_COLUMNS:
            raise ValueError(f"Неизвестный параметр кривой: {param}")
        db_curves = get_curves(session, [int(i) for i in need_ids], param)

    results = []
    for curve in curves:
        rid = curve.get("id")
        points = curve.get("points") or db_curves.get(str(rid), [])
        points = [(float(p[0]), float(p[1])) for p in points if len(p) >= 2]
        results.append(_analyze_curve(rid, points, degree, a_bound, b_bound, exclude_edges, approx_step))

    return {
        "degree": degree,
        "interval": {"a": a_bound, "b": b_bound, "excludeEdges": exclude_edges},
        "results": results,
    }


def _analyze_curve(
    rid: int | None,
    points: list[tuple[float, float]],
    degree: int,
    a_bound: float,
    b_bound: float,
    exclude_edges: bool,
    approx_step: float,
) -> dict:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    mono = math_engine.monotonicity(xs, ys, a_bound, b_bound, degree, exclude_edges)
    jmp = math_engine.jumps(xs, ys, a_bound, b_bound, degree, exclude_edges)
    fit_xs = [x for x in xs if a_bound <= x <= b_bound]
    fit_ys = [y for x, y in zip(xs, ys, strict=False) if a_bound <= x <= b_bound]
    coeffs = math_engine.poly_fit(fit_xs, fit_ys, degree)
    ext = math_engine.extremes(coeffs, a_bound, b_bound, 0.25)

    approx: list[list[float]] = []
    if xs:
        lo, hi = min(xs), max(xs)
        n = max(2, int((hi - lo) / max(0.05, approx_step)) + 1)
        approx = [
            [lo + (hi - lo) * i / (n - 1), math_engine.poly_val(coeffs, lo + (hi - lo) * i / (n - 1))]
            for i in range(n)
        ]

    return {
        "id": rid,
        "nPoints": len(points),
        "coeffs": coeffs,
        "approx": approx,
        "mono": {"delta": mono.delta, "tAtMax": mono.t_at_max},
        "jumps": {
            "jumpPlus": jmp.jump_plus,
            "tPlus": jmp.t_plus,
            "jumpMinus": jmp.jump_minus,
            "tMinus": jmp.t_minus,
        },
        "extremes": {"tMax": ext.t_max, "tMin": ext.t_min},
    }
