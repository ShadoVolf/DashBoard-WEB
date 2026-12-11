"""Расчётный движок частотомера Ч3-85/6 (issue #19).

Точный порт FrequencyMeasure/calculations.py из DashBoard_New; эталон
проверки — mathEngine.ts (dasboard_ts), toPpm/calcResidualsPpm/
calcMonotonicityPpm/calcOutliers (см. tools/gen_measure_reference.mjs, tests/test_measure.py).

Отличие от оригинала (как у math_engine.py для ТЧХ):
- numpy не используется — полином считаем честным портом mathEngine.ts
  (poly_fit + poly_val из math_engine);
- всё считается pure-функциями без состояния.
"""

from __future__ import annotations

from . import math_engine

# Частотомер по умолчаниюанию: gate_time 0.1 c, интервал опроса 0.05 c
# (FrequencyMeasure/config.py DEFAULT_CONFIG)
FREQ_DEVICE_DEFAULTS: dict = {
    "resource": "auto",
    "baudrate": 9600,
    "gateTime": 0.1,
    "timeoutMs": 5000,
    "pollInterval": 0.05,
}

# Условия приёмки результата (FrequencyMeasure/config.py DEFAULT_CONFIG)
FREQ_ACCEPTANCE_DEFAULTS: dict = {
    "maxPpm": 100.0,
    "minPpm": -100.0,
    "maxMonotonicityPpm": 50.0,
    # в Ч3-85/6 порог выброса задаётся явно (в mathEngine.ts по умолчанию 1.0)
    "outlierThresholdPpm": 20.0,
}

# Условия остановки измерения: стабилизация epsilon 2 ppm на окне 15 отсчётов
FREQ_MEASUREMENT_DEFAULTS: dict = {
    "epsilon": 2.0,
    "epsilonWindow": 15,
    "minDuration": 10.0,
    "maxDuration": 3600.0,
    "minFrequency": 1000.0,
    "signalStableTime": 0.5,
}


def to_ppm(freq_hz: float, nominal_hz: float) -> float:
    """Отклонение частоты от номинала, ppm (порт to_ppm)."""
    if not nominal_hz or nominal_hz <= 0:
        return 0.0
    return (freq_hz - nominal_hz) / nominal_hz * 1e6


def calc_residuals_ppm(
    freqs: list[float],
    nominal_hz: float,
    window: int = 15,
    poly_deg: int = 2,
) -> list[float]:
    """Невязки кривой относительно локальной полиномиальной аппроксимации, ppm.

    Порт calc_residuals_ppm / calcResidualsPpm: в окне ±window/2 (мин. 2
    отсчётов) строится полином poly_deg; невязка точки — отклонение
    факта от аппроксимации, нормированное на номинал.
    """
    if len(freqs) < 5 or not nominal_hz:
        return [0.0] * len(freqs)
    n = len(freqs)
    half = max(2, window // 2)
    res: list[float] = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        xs = [float(k) for k in range(lo, hi)]
        ys = [freqs[k] for k in range(lo, hi)]
        if len(xs) <= poly_deg:
            res.append(0.0)
            continue
        coeffs = math_engine.poly_fit(xs, ys, poly_deg)
        y_fit = math_engine.poly_val(coeffs, float(i))
        res.append(((freqs[i] - y_fit) / nominal_hz) * 1e6)
    return res


def calc_monotonicity_ppm(
    freqs: list[float],
    nominal_hz: float,
    window: int = 15,
    poly_deg: int = 2,
) -> float:
    """Максимальное |невязка| — «монотонность» выбега частоты, ppm.

    Порт calc_monotonicity_ppm (максимальное отклонение от аппроксимирующей
    функции); в Ч3-85/6 сравнивается с maxMonotonicityPpm).
    """
    res = calc_residuals_ppm(freqs, nominal_hz, window, poly_deg)
    if not res:
        return 0.0
    return max(abs(v) for v in res)


def calc_ppm_relative(freqs: list[float], ref_hz: float | None = None) -> list[float]:
    """Отклонения частот в ppm относительно опорной (порт calc_ppm_relative).

    Если опорная не задана — берётся последняя точка (конец измерения).
    """
    f = [float(v) for v in freqs if v is not None]
    if not f:
        return []
    ref = float(f[-1]) if not ref_hz or ref_hz <= 0 else float(ref_hz)
    if ref <= 0:
        return [0.0] * len(f)
    return [(v - ref) / ref * 1e6 for v in f]


def calc_outliers(
    freqs: list[float],
    nominal_hz: float,
    threshold_ppm: float = 1.0,
    window: int = 15,
    poly_deg: int = 2,
) -> float:
    """Максимум |невязки| среди точек, где |невязка| > threshold_ppm (порт calc_outliers)."""
    res = calc_residuals_ppm(freqs, nominal_hz, window, poly_deg)
    if not res:
        return 0.0
    hits = [abs(v) for v in res if abs(v) > threshold_ppm]
    return max(hits) if hits else 0.0
