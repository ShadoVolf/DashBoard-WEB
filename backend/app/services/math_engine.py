"""Мат-движок ТЧХ — порт dasboard_ts/src/utils/mathEngine.ts (issue #11).

Источники оригинала (см. докстринг mathEngine.ts):
- ResonatorGraph/polynomial.py — МНК-полином, монотонность, перпендикулярные
  скачки, экстремумы, KDE по Сильверману;
- Statistik/Operations.py — очистка аномалий 1.5×IQR, статистика слота.

Все функции оперируют float (IEEE 754 double) и повторяют порядок операций
оригинала, поэтому результаты совпадают с mathEngine.ts до ~1e-12
(сверка в tests/test_math_engine.py против эталона, сгенерированного node).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


def poly_fit(x: list[float], y: list[float], degree: int) -> list[float]:
    """МНК-полином: нормальные уравнения + Гаусс с частичным выбором ведущего.

    Возвращает коэффициенты от старшей степени к свободному члену
    [a_d, ..., a_1, a_0] — как numpy.polyfit.
    """
    n = min(len(x), len(y))
    if n == 0:
        return [0.0] * (degree + 1)
    deg = max(0, min(degree, n - 1))
    m = deg + 1

    x_mean = sum(x[:n]) / n
    xs = [v - x_mean for v in x[:n]]

    a = [[0.0] * m for _ in range(m)]
    b = [0.0] * m

    pow_sums = [0.0] * (2 * m)
    for i in range(n):
        p = 1.0
        for k in range(2 * m):
            pow_sums[k] += p
            p *= xs[i]
        py = y[i]
        for row in range(m):
            b[row] += py
            py *= xs[i]

    for r in range(m):
        for c in range(m):
            a[r][c] = pow_sums[r + c]

    # Гауссово исключение с частичным выбором ведущего элемента
    for col in range(m):
        max_row = col
        max_val = abs(a[col][col])
        for r in range(col + 1, m):
            if abs(a[r][col]) > max_val:
                max_val = abs(a[r][col])
                max_row = r
        if max_row != col:
            a[col], a[max_row] = a[max_row], a[col]
            b[col], b[max_row] = b[max_row], b[col]
        pivot = 1e-14 if abs(a[col][col]) < 1e-14 else a[col][col]
        for r in range(col + 1, m):
            factor = a[r][col] / pivot
            for c in range(col, m):
                a[r][c] -= factor * a[col][c]
            b[r] -= factor * b[col]

    c_asc = [0.0] * m
    for r in range(m - 1, -1, -1):
        s = b[r]
        for c in range(r + 1, m):
            s -= a[r][c] * c_asc[c]
        diag = 1e-14 if abs(a[r][r]) < 1e-14 else a[r][r]
        c_asc[r] = s / diag

    # Обратный сдвиг полинома (x - xMean) → x через биномиальное разложение
    unshifted = [0.0] * m
    for k in range(m):
        ck = c_asc[k]
        binom = 1.0
        for j in range(k + 1):
            unshifted[j] += ck * binom * (-x_mean) ** (k - j)
            binom = binom * (k - j) / (j + 1)

    return list(reversed(unshifted))


def poly_val(coeffs_desc: list[float], x: float) -> float:
    acc = 0.0
    for c in coeffs_desc:
        acc = acc * x + c
    return acc


def poly_der(coeffs_desc: list[float]) -> list[float]:
    n = len(coeffs_desc)
    if n <= 1:
        return [0.0]
    return [coeffs_desc[i] * (n - 1 - i) for i in range(n - 1)]


@dataclass
class MonoResult:
    delta: float
    t_at_max: float | None
    coeffs: list[float] = field(default_factory=lambda: [0.0])


def monotonicity(
    x: list[float],
    y: list[float],
    a_bound: float,
    b_bound: float,
    degree: int,
    exclude_edges: bool = True,
) -> MonoResult:
    """Монотонность: максимальное |отклонение| узла от полинома на [A, B]."""
    pairs = [
        (xi, yi)
        for xi, yi in zip(x, y, strict=False)
        if a_bound <= xi <= b_bound and math.isfinite(xi) and math.isfinite(yi)
    ]
    if len(pairs) < degree + 1:
        return MonoResult(delta=0.0, t_at_max=None, coeffs=[0.0])
    x_in = [p[0] for p in pairs]
    y_in = [p[1] for p in pairs]
    coeffs = poly_fit(x_in, y_in, degree)
    deltas = [poly_val(coeffs, xv) - yv for xv, yv in zip(x_in, y_in, strict=False)]

    eval_indices = list(range(len(x_in)))
    if exclude_edges and len(deltas) > 2:
        order = sorted(eval_indices, key=lambda i: x_in[i])
        drop_first, drop_last = order[0], order[-1]
        eval_indices = [i for i in eval_indices if i not in (drop_first, drop_last)]
    if not eval_indices:
        return MonoResult(delta=0.0, t_at_max=None, coeffs=coeffs)

    best_idx = eval_indices[0]
    best_abs = abs(deltas[best_idx])
    for idx in eval_indices:
        if abs(deltas[idx]) > best_abs:
            best_abs = abs(deltas[idx])
            best_idx = idx
    return MonoResult(delta=deltas[best_idx], t_at_max=x_in[best_idx], coeffs=coeffs)


@dataclass
class JumpsResult:
    jump_plus: float
    t_plus: float | None
    jump_minus: float
    t_minus: float | None


def jumps(
    x: list[float],
    y: list[float],
    a_bound: float,
    b_bound: float,
    degree: int,
    exclude_edges: bool = False,
) -> JumpsResult:
    """Скачки: перпендикулярное расстояние до кривой P(T): (y − P(x)) / √(1 + P′(x)²)."""
    pairs = [
        (xi, yi)
        for xi, yi in zip(x, y, strict=False)
        if a_bound <= xi <= b_bound and math.isfinite(xi) and math.isfinite(yi)
    ]
    if len(pairs) < degree + 1:
        return JumpsResult(jump_plus=0.0, t_plus=None, jump_minus=0.0, t_minus=None)
    x_in = [p[0] for p in pairs]
    y_in = [p[1] for p in pairs]
    coeffs = poly_fit(x_in, y_in, degree)
    d_coeffs = poly_der(coeffs)
    perp = [
        (yv - poly_val(coeffs, xv)) / math.sqrt(1.0 + poly_val(d_coeffs, xv) ** 2)
        for xv, yv in zip(x_in, y_in, strict=False)
    ]

    eval_indices = list(range(len(x_in)))
    if exclude_edges and len(perp) > 2:
        order = sorted(eval_indices, key=lambda i: x_in[i])
        eval_indices = [i for i in eval_indices if i not in (order[0], order[-1])]
    if not eval_indices:
        return JumpsResult(jump_plus=0.0, t_plus=None, jump_minus=0.0, t_minus=None)

    i_max = i_min = eval_indices[0]
    for idx in eval_indices:
        if perp[idx] > perp[i_max]:
            i_max = idx
        if perp[idx] < perp[i_min]:
            i_min = idx

    return JumpsResult(
        jump_plus=perp[i_max] if perp[i_max] > 0 else 0.0,
        t_plus=x_in[i_max] if perp[i_max] > 0 else None,
        jump_minus=perp[i_min] if perp[i_min] < 0 else 0.0,
        t_minus=x_in[i_min] if perp[i_min] < 0 else None,
    )


@dataclass
class ExtremesResult:
    t_max: float | None
    t_min: float | None


def extremes(coeffs: list[float], a_bound: float, b_bound: float, step: float = 0.05) -> ExtremesResult:
    """Локальные экстремумы полинома на [A, B] с шагом step."""
    xs: list[float] = []
    v = a_bound
    while v <= b_bound + step / 2:
        xs.append(v)
        v += step
    if len(xs) < 3:
        return ExtremesResult(t_max=None, t_min=None)
    ys = [poly_val(coeffs, xv) for xv in xs]
    t_max: float | None = None
    t_min: float | None = None
    for i in range(len(ys) - 2):
        d1 = ys[i + 1] - ys[i]
        d2 = ys[i + 2] - ys[i + 1]
        if d1 > 0 and d2 <= 0:
            t_max = xs[i + 1]
        elif d1 < 0 and d2 >= 0:
            t_min = xs[i + 1]
    return ExtremesResult(t_max=t_max, t_min=t_min)


def quantile_sorted(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return 0.0
    pos = (len(sorted_values) - 1) * q
    base = math.floor(pos)
    rest = pos - base
    if base + 1 < len(sorted_values):
        return sorted_values[base] + rest * (sorted_values[base + 1] - sorted_values[base])
    return sorted_values[base]


@dataclass
class KdeResult:
    xs: list[float] = field(default_factory=list)
    ys: list[float] = field(default_factory=list)


def gaussian_kde(values: list[float], n_points: int = 180) -> KdeResult:
    """KDE с гауссовым ядром; полоса пропускания — правило Сильвермана."""
    x = [v for v in values if math.isfinite(v)]
    n = len(x)
    if n == 0:
        return KdeResult()
    if n == 1:
        return KdeResult(xs=[x[0]], ys=[1.0])

    sorted_v = sorted(x)
    if sorted_v[0] == sorted_v[-1]:
        return KdeResult()

    mean = sum(x) / n
    variance = sum((v - mean) ** 2 for v in x) / max(1, n - 1)
    std = math.sqrt(variance)
    iqr = quantile_sorted(sorted_v, 0.75) - quantile_sorted(sorted_v, 0.25)
    a = min(std, iqr / 1.34) if (std > 0 and iqr > 0) else (std or iqr or 1)
    if a <= 0:
        a = 1.0
    bw = 0.9 * a * n ** (-0.2)
    if bw <= 0:
        bw = 1.0

    lo = sorted_v[0] - 3 * bw
    hi = sorted_v[-1] + 3 * bw
    norm = 1.0 / (n * bw * math.sqrt(2 * math.pi))

    xs: list[float] = []
    ys: list[float] = []
    for i in range(n_points):
        xv = lo + (hi - lo) * i / (n_points - 1)
        s = 0.0
        for xj in x:
            z = (xv - xj) / bw
            s += math.exp(-0.5 * z * z)
        xs.append(xv)
        ys.append(s * norm)
    return KdeResult(xs=xs, ys=ys)


@dataclass
class SlotStat:
    """Статистика слота/МСК — порт computeSlotStats (Statistik/Operations.py)."""

    max: float
    min: float
    mean: float
    median: float
    std: float
    lower_bound: float | None
    upper_bound: float | None
    anomal_count: int
    bad_count: int
    total: int
    yield_pct: float

    def to_dict(self) -> dict:
        return {
            "max": self.max,
            "min": self.min,
            "mean": self.mean,
            "median": self.median,
            "std": self.std,
            "lowerBound": self.lower_bound,
            "upperBound": self.upper_bound,
            "anomalCount": self.anomal_count,
            "badCount": self.bad_count,
            "total": self.total,
            "yieldPct": self.yield_pct,
        }


@dataclass
class SlotStatsResult:
    stats: SlotStat
    cleaned_values: list[float] = field(default_factory=list)


def compute_slot_stats(
    raw_values: list[float],
    lower_bound: float | None,
    upper_bound: float | None,
    clear_anomalies: bool,
) -> SlotStatsResult:
    """N, мин/макс, среднее, медиана, СКО, брак по нормам, выбросы 1.5×IQR, выход годных."""
    valid = [v for v in raw_values if math.isfinite(v) and abs(v) < 1e12]
    if not valid:
        return SlotStatsResult(
            stats=SlotStat(
                max=0.0, min=0.0, mean=0.0, median=0.0, std=0.0,
                lower_bound=lower_bound, upper_bound=upper_bound,
                anomal_count=0, bad_count=0, total=0, yield_pct=0.0,
            ),
            cleaned_values=[],
        )

    sorted_all = sorted(valid)
    q1 = quantile_sorted(sorted_all, 0.25)
    q3 = quantile_sorted(sorted_all, 0.75)
    iqr = q3 - q1
    lo_fence = q1 - 1.5 * iqr
    hi_fence = q3 + 1.5 * iqr

    anomalies = [v for v in valid if v < lo_fence or v > hi_fence]
    working = [v for v in valid if lo_fence <= v <= hi_fence] if clear_anomalies else valid

    active = working if working else valid
    sorted_active = sorted(active)
    mean = sum(active) / len(active)
    median = quantile_sorted(sorted_active, 0.5)
    std = (
        math.sqrt(sum((v - mean) ** 2 for v in active) / (len(active) - 1))
        if len(active) > 1
        else 0.0
    )

    bad_count = 0
    for v in active:
        too_low = lower_bound is not None and v < lower_bound
        too_high = upper_bound is not None and v > upper_bound
        if too_low or too_high:
            bad_count += 1

    total = len(active)
    yield_pct = ((total - bad_count) / total) * 100 if total > 0 else 0.0

    return SlotStatsResult(
        stats=SlotStat(
            max=sorted_active[-1],
            min=sorted_active[0],
            mean=mean,
            median=median,
            std=std,
            lower_bound=lower_bound,
            upper_bound=upper_bound,
            anomal_count=len(anomalies),
            bad_count=bad_count,
            total=total,
            yield_pct=yield_pct,
        ),
        cleaned_values=active,
    )
