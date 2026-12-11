"""Сервисы измерений (issue #19): Ч3-85/6, стенд РТ, виртуальный замер, профили.

Порты из DashBoard_New:
- FrequencyMeasure — расчёты в measure_engine (to_ppm/невязки/монотонность/выбросы),
  условия приёмки и симуляция выбега частоты (веб-версия без VISA/COM — режим
  «интерактивной симуляции», как описано в справке dasboard_ts);
- RT/RT_TECH_Parameters — параметры РТ-стенда Imax/Iust/Uust_1/DF_Time_1 хранятся
  в спецификации (Specification), ход разогрева моделируется переходными кривыми;
- Virtual_Measure/Virtual_Data.py — generate_value/_delta_max (uniform-отклонение,
  brute-force с сохранением статуса годности, отсечка 0-маркера), настройки
  virtual_settings.json;
- TempOutlier_Correction/logic.py — MAD-порог выброса (MAD_K=3.0, sigma=1.4826·MAD),
  regression_replace (полином по хорошим точкам), OUTLIER_MARKER=100000.0;
- измерения электрических параметров — сессии замеров из psi_measure_id + psidata
  (KH7700 / TCH2200 / Saunders 250B, как в MeasurementsView dasboard_ts).
"""

from __future__ import annotations

import logging
import math
import random
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import (
    ProfileData,
    Psidata,
    PsidataTemp,
    PsiMeasureId,
    Specification,
    TemperatureProfile,
)
from . import measure_engine
from .measurement_service import CURVE_PARAM_COLUMNS

log = logging.getLogger("dashboard.measure")

# Установки измерения электрических параметров (прототип MeasurementsView:
# машина назначается детерминированно по measure_id)
ELEC_MACHINES = ["KH7700", "TCH2200", "Saunders 250B"]

# --- Virtual_Measure/virtual_settings.json (значения по умолчанию) ----------
VIRTUAL_SETTINGS_DEFAULTS: dict = {
    "variance": {
        "maxDeltaPercent": 0.8,
        "maxDeltaAbsolute": 0.15,
        "useAbsolute": False,
        "preserveStatus": True,
        "maxAttempts": 64,
    },
    "lastUsed": {
        "spc": "",
        "msk": "VIRT-2026-01",
        "onlyGood": False,
        "machineType": "KH7700",
        "machineSn": "0271",
    },
}

# --- TempOutlier_Correction/constants.py -------------------------------------
OUTLIER_MARKER = 100000.0
MAD_K = 3.0  # робастный порог: |x - медиана| > MAD_K * 1.4826 * MAD


# ===========================================================================
# Ч3-85/6 — частотомер
# ===========================================================================

def freq_simulate(
    nominal_hz: float,
    count: int = 40,
    drift_ppm: float = -45.0,
    noise_ppm: float = 0.45,
    glitch: bool = True,
    seed: int | None = None,
) -> list[float]:
    """Симуляция кривой выбега частоты Ч3-85/6 (режим без прибора).

    Порт симуляции прототипа MeasurementsView: экспоненциальный выбег
    drift·exp(−i/14) + синусоида ±0.6 ppm + одиночный выброс (глитч) + шум.
    """
    nominal_hz = float(nominal_hz or 0) or 10_000_000
    count = max(1, min(int(count), 500))
    rand = random.Random(seed)
    samples: list[float] = []
    for i in range(count):
        drift = drift_ppm * math.exp(-i / 14) + math.sin(i / 4) * 0.6
        noise = (rand.random() - 0.5) * noise_ppm * 2 if seed is None else (rand.random() - 0.5) * noise_ppm * 2
        glitch_ppm = 1.8 if (glitch and i == 23) else 0.0
        samples.append(nominal_hz + ((drift + noise + glitch_ppm) * nominal_hz) / 1e6)
    return samples


def freq_analyze(
    samples: list[float],
    nominal_hz: float,
    window: int = 15,
    poly_deg: int = 2,
    threshold_ppm: float = 1.0,
) -> dict:
    """Полный расчёт Ч3-85/6: ppm, невязки, монотонность, выбросы, приёмка."""
    nominal_hz = float(nominal_hz or 0)
    samples = [float(v) for v in samples or []]
    ppms = [measure_engine.to_ppm(v, nominal_hz) for v in samples]
    residuals = measure_engine.calc_residuals_ppm(samples, nominal_hz, window, poly_deg)
    mono = measure_engine.calc_monotonicity_ppm(samples, nominal_hz, window, poly_deg)
    outlier = measure_engine.calc_outliers(samples, nominal_hz, threshold_ppm, window, poly_deg)
    outlier_count = sum(1 for v in residuals if abs(v) > threshold_ppm)

    acc = measure_engine.FREQ_ACCEPTANCE_DEFAULTS
    latest_ppm = ppms[-1] if ppms else 0.0
    acceptance = {
        "maxPpm": acc["maxPpm"],
        "minPpm": acc["minPpm"],
        "maxMonotonicityPpm": acc["maxMonotonicityPpm"],
        "outlierThresholdPpm": threshold_ppm,
        "latestPpm": latest_ppm,
        "inPpmRange": acc["minPpm"] <= latest_ppm <= acc["maxPpm"],
        "monotonicityOk": mono <= acc["maxMonotonicityPpm"],
        "outliersOk": outlier_count == 0,
        "passed": (
            acc["minPpm"] <= latest_ppm <= acc["maxPpm"]
            and mono <= acc["maxMonotonicityPpm"]
            and outlier_count == 0
        ),
    }

    # Таблица невязок: индекс, частота, ppm, невязка
    table = [
        {
            "index": i,
            "freqHz": samples[i],
            "ppm": ppms[i],
            "residualPpm": residuals[i],
            "outlier": abs(residuals[i]) > threshold_ppm,
        }
        for i in range(len(samples))
    ]
    return {
        "count": len(samples),
        "nominalHz": nominal_hz,
        "window": window,
        "polyDeg": poly_deg,
        "thresholdPpm": threshold_ppm,
        "ppm": ppms,
        "residualsPpm": residuals,
        "monotonicityPpm": mono,
        "outlierPpm": outlier,
        "outlierCount": outlier_count,
        "latestPpm": latest_ppm,
        "latestHz": samples[-1] if samples else nominal_hz,
        "acceptance": acceptance,
        "table": table,
    }


# ===========================================================================
# Стенд РТ
# ===========================================================================

def rt_params(session: Session, spec_name: str) -> dict:
    """Параметры РТ-стенда из спецификации (Imax/Iust/Uust_1/DF_Time_1)."""
    spec = _find_spec(session, spec_name)
    if spec is None:
        raise ValueError(f"Спецификация {spec_name!r} не найдена")
    params = {
        "iMax": spec.imax if spec.imax is not None else 420.0,
        "iUst": spec.iust if spec.iust is not None else 145.0,
        "uUst1": spec.uust_1 if spec.uust_1 is not None else 12.0,
        "dfTime1Ppm": spec.df_time_1 if spec.df_time_1 is not None else 0.08,
    }
    return {"spec": spec.name, "params": params, "hasRt": _has_rt(spec)}


def _has_rt(spec: Specification) -> bool:
    return any(v is not None for v in (spec.imax, spec.iust, spec.uust_1, spec.df_time_1))


def _find_spec(session: Session, name_or_id: str) -> Specification | None:
    value = str(name_or_id)
    if value.isdigit():
        row = session.get(Specification, int(value))
        if row is not None:
            return row
    return session.query(Specification).filter(Specification.name == value).first()


def rt_run(session: Session, spec_name: str, duration_min: float = 30.0, step_min: float = 0.5) -> dict:
    """Ход измерения на стенде РТ: разогрев → установившийся режим.

    Веб-версия стенда (Обзор-304 / DM858) работает в режиме симуляции:
    ток разогрева спадает от Imax к Iуст, уход частоты стабилизируется
    к DF_Time_1 (кривая переходного процесса — как в прототипе MeasurementsView).
    """
    info = rt_params(session, spec_name)
    params = info["params"]
    duration = max(1.0, min(float(duration_min), 180.0))
    step = max(0.1, min(float(step_min), 5.0))

    a0_ppm = 18.0  # начальный уход при включении (прототип: 18·exp(−t/4.5) − 0.15)
    tau_f = 4.5  # мин, постоянная стабилизации частоты
    tau_i = 1.5  # мин, постоянная спада тока разогрева
    tau_u = 0.8  # мин, постоянная термодатчика

    points = []
    steps = int(round(duration / step))
    for k in range(steps + 1):
        t = k * step
        df_ppm = (a0_ppm - params["dfTime1Ppm"]) * math.exp(-t / tau_f) + params["dfTime1Ppm"]
        i_ma = params["iUst"] + (params["iMax"] - params["iUst"]) * math.exp(-t / tau_i)
        u_v = params["uUst1"] * (1.0 - 0.15 * math.exp(-t / tau_u))
        points.append({"t": round(t, 2), "dfPpm": round(df_ppm, 4), "iMa": round(i_ma, 2), "uV": round(u_v, 3)})

    # время установления: |dF/dt| < 0.01 ppm/мин
    stable_min = None
    for i in range(1, len(points)):
        rate = abs(points[i]["dfPpm"] - points[i - 1]["dfPpm"]) / step
        if rate < 0.01:
            stable_min = points[i]["t"]
            break

    return {
        "spec": info["spec"],
        "params": params,
        "durationMin": duration,
        "stepMin": step,
        "points": points,
        "stableMin": stable_min,
        "uom": {"df": "ppm", "i": "мА", "u": "В", "t": "мин"},
    }


# ===========================================================================
# Виртуальный замер (порт Virtual_Measure/Virtual_Data.py)
# ===========================================================================

def _delta_max(base_val: float | None, settings: dict) -> float:
    """Порт _delta_max: допуск вариации — в % от базового значения или абсолютный."""
    v = settings.get("variance", {})
    use_abs = bool(v.get("useAbsolute", False))
    pct = abs(float(v.get("maxDeltaPercent", 0.5)))
    abs_val = abs(float(v.get("maxDeltaAbsolute", 0.05)))
    if use_abs:
        return abs_val
    if base_val is None:
        return 0.0
    d = abs(float(base_val)) * pct / 100.0
    if d < 1e-12:
        d = abs_val
    return d


def _in_spec(val: float, min_v: float | None, max_v: float | None) -> bool:
    """Порт _in_spec: значение в допуске (граница None не проверяется)."""
    if min_v is not None and val < float(min_v):
        return False
    if max_v is not None and val > float(max_v):
        return False
    return True


def generate_value(
    base_val: float | None,
    min_v: float | None,
    max_v: float | None,
    settings: dict,
    rand: random.Random,
    param_name: str | None = None,
) -> float | None:
    """Сгенерировать значение с отклонением ±delta_max (порт generate_value).

    Порядок (без MLP-стадия веб-версии — только детерминированные режимы):
      1. Отсечка 0-маркера (0 вне [min,max] → None — параметр не измерялся).
      2. preserve_status=False → uniform-отклонение.
      3. preserve_status=True → brute-force перебор, затем uniform в интервале
         того же статуса годности, что у базового значения.
    """
    if base_val is None:
        return None
    base_val = float(base_val)

    # ---- Отсечка 0-маркера ----
    if base_val == 0.0:
        eps = 1e-12
        zero_out_of_spec = (min_v is not None and min_v > eps) or (max_v is not None and max_v < -eps)
        if zero_out_of_spec:
            return None

    v = settings.get("variance", {})
    preserve = bool(v.get("preserveStatus", True))

    delta_max = _delta_max(base_val, settings)
    if delta_max <= 0 and not preserve:
        return base_val

    base_in = _in_spec(base_val, min_v, max_v)

    # ---- Без сохранения статуса: uniform-отклонение ----
    if not preserve:
        if delta_max <= 0:
            return base_val
        return base_val + rand.uniform(-delta_max, delta_max)

    # ---- Brute-force перебор (MLP-стадия десктопа не переносится) ----
    attempts = int(v.get("maxAttempts", 64))
    if delta_max <= 0:
        return base_val
    for _ in range(attempts):
        cand = base_val + rand.uniform(-delta_max, delta_max)
        if _in_spec(cand, min_v, max_v) == base_in:
            return cand

    eps = abs(delta_max) * 1e-3 + 1e-12
    if base_in:
        lo, hi = base_val - delta_max, base_val + delta_max
        if min_v is not None:
            lo = max(lo, float(min_v) + eps)
        if max_v is not None:
            hi = min(hi, float(max_v) - eps)
        if lo > hi:
            return base_val
        return rand.uniform(lo, hi)
    if min_v is not None and base_val < float(min_v):
        hi = float(min_v) - eps
        lo = min(base_val - delta_max, hi - delta_max)
        return rand.uniform(lo, hi)
    if max_v is not None and base_val > float(max_v):
        lo = float(max_v) + eps
        hi = max(base_val + delta_max, lo + delta_max)
        return rand.uniform(lo, hi)
    return base_val


# Параметры виртуального замера: (ключ API, атрибут Psidata, ключ нормы)
_VIRT_PARAMS: list[tuple[str, str, str]] = [
    ("Fr", "f", "Fr"),
    ("Fs", "fs_ppm", "Fs"),
    ("FL", "fl_ppm", "FL"),
    ("R", "r", "R"),
    ("C0", "c0", "C0"),
    ("C1", "cq", "C1"),
    ("L1", "l1", "L1"),
    ("Q", "q", "Q"),
]


def virtual_create(
    session: Session,
    spc: str,
    msk: str,
    count: int,
    settings: dict | None = None,
    operator: str = "",
) -> dict:
    """Сформировать виртуальный замер (партию) и записать в БД.

    Базовые строки — измерения спецификации spc (psidata); значения
    генерируются generate_value с настройками variance; статусы годности
    пересчитываются по нормам спецификации (или сохраняются базовые при
    preserve_status). Кривые ТЧХ клонируются из базовых строк.
    """
    settings = settings or VIRTUAL_SETTINGS_DEFAULTS
    spec = _find_spec(session, spc)
    if spec is None:
        raise ValueError(f"Спецификация {spc!r} не найдена")
    count = max(1, min(int(count), 200))
    msk = (msk or "").strip() or f"VIRT-{datetime.now().strftime('%Y-%m')}"
    if session.query(Psidata).filter(Psidata.msk == msk).count() > 0:
        raise ValueError(f"МСК {msk!r} уже есть в базе — укажите другое имя")

    base_rows = (
        session.query(Psidata)
        .filter(Psidata.spc == spec.name)
        .order_by(Psidata.measure_id, Psidata.n)
        .all()
    )
    if not base_rows:
        raise ValueError(f"У спецификации {spec.name!r} нет измерений — нечего брать за основу")

    norms = spec.norms_dict()
    rand = random.Random()

    next_measure_id = (session.query(PsiMeasureId.measure_id).order_by(PsiMeasureId.measure_id.desc()).first() or [0])[0] + 1
    measure = PsiMeasureId(
        measure_id=next_measure_id,
        msk=msk,
        file="virtual_measure",
        program_type="ПСИ",
        operator=operator or "virtual",
        notes="Виртуальный замер (порт Virtual_Measure)",
        make_date=datetime.now().strftime("%d.%m.%Y"),
    )
    session.add(measure)

    date_str = datetime.now().strftime("%d.%m.%Y")
    preserve_status = bool(settings.get("variance", {}).get("preserveStatus", True))
    created: list[dict] = []
    stats = {"total": 0, "pass": 0, "fail": 0}

    for i in range(count):
        src = base_rows[i % len(base_rows)]
        n_val = f"{msk.rstrip('*')}-{i + 1:03d}"
        row = Psidata(
            measure_id=next_measure_id,
            n=n_val,
            msk=msk,
            spc=spec.name,
            date=date_str,
            file="virtual_measure",
            psi_type="ПСИ",
            virtual_data=True,
        )
        # производные скалярные метрики (не участвуют в генерации — копируем)
        row.fmax, row.fmin, row.fptp = src.fmax, src.fmin, src.fptp
        row.mono, row.mono_t = src.mono, src.mono_t
        row.slope, row.turn_over = src.slope, src.turn_over
        row.rb, row.rc_rb, row.spur = src.rb, src.rc_rb, src.spur

        for api_key, attr, norm_key in _VIRT_PARAMS:
            base_val = getattr(src, attr)
            norm = norms.get(norm_key) or {}
            if not norm.get("use"):
                min_v = max_v = None
            else:
                min_v, max_v = norm.get("min"), norm.get("max")
            val = generate_value(base_val, min_v, max_v, settings, rand, param_name=api_key)
            if val is None:
                val = 0.0
            setattr(row, attr, round(float(val), 4))

        # статус: пересчёт по нормам либо сохранение базового
        if preserve_status:
            status = src.status or "Годен"
        else:
            status, defect = _status_by_norms(row, norms)
            row.status2 = defect
        row.status = status if status in ("Годен", "Брак") else "Годен"
        if row.status == "Брак":
            row.ko = True
        session.add(row)
        session.flush()

        # клонирование кривой ТЧХ базовой строки
        for temp_row in (
            session.query(PsidataTemp)
            .filter(PsidataTemp.measure_id == src.measure_id, PsidataTemp.n == src.n)
            .order_by(PsidataTemp.temp)
            .all()
        ):
            session.add(
                PsidataTemp(
                    measure_id=next_measure_id,
                    n=n_val,
                    temp=temp_row.temp,
                    f=temp_row.f,
                    fl=temp_row.fl,
                    r=temp_row.r,
                    mono=temp_row.mono,
                    q=temp_row.q,
                    c0=temp_row.c0,
                    cq=temp_row.cq,
                    rb=temp_row.rb,
                    l1=temp_row.l1,
                    file="virtual_measure",
                )
            )

        stats["total"] += 1
        if row.status == "Годен":
            stats["pass"] += 1
        else:
            stats["fail"] += 1
        created.append({"id": row.id, "n": n_val, "Fr": row.f, "R": row.r, "status": row.status})

    session.commit()
    log.info("Виртуальный замер %s: %d строк (спец. %s)", msk, count, spec.name)
    return {
        "ok": True,
        "msk": msk,
        "measureId": next_measure_id,
        "spec": spec.name,
        "count": count,
        "stats": stats,
        "resonators": created[:50],
    }


def _status_by_norms(row: Psidata, norms: dict) -> tuple[str, str | None]:
    """Годен/Брак по нормам спецификации (как build_archive_status_df в архиве)."""
    for _api_key, attr, norm_key in _VIRT_PARAMS:
        norm = norms.get(norm_key) or {}
        if not norm.get("use"):
            continue
        val = getattr(row, attr)
        if val is None:
            continue
        if not _in_spec(float(val), norm.get("min"), norm.get("max")):
            return "Брак", norm.get("code")
    return "Годен", None


# ===========================================================================
# Температурные профили и коррекция выбросов
# ===========================================================================

def temp_profiles(session: Session) -> dict:
    """Список температурных профилей ПСИ (temperatureprofile + profiledata)."""
    out: list[dict] = []
    for profile in session.query(TemperatureProfile).order_by(TemperatureProfile.id).all():
        points = [
            int(p.temperature)
            for p in session.query(ProfileData)
            .filter(ProfileData.profile_index == profile.id)
            .order_by(ProfileData.n)
            .all()
        ]
        if not points:
            points = [float(t) for t in (profile.temperatures or "").split()]
        out.append(
            {
                "id": profile.id,
                "name": profile.name,
                "description": profile.interval_name or "",
                "points": points,
            }
        )
    return {"count": len(out), "profiles": out}


def _mad_threshold(values: list[float]) -> tuple[float, float, float | None]:
    """Порт _mad_threshold: (медиана, sigma = 1.4826·MAD, порог = MAD_K·sigma)."""
    arr = [float(v) for v in values if v is not None and v != OUTLIER_MARKER]
    if not arr:
        return 0.0, 0.0, None
    arr.sort()
    n = len(arr)
    med = arr[n // 2] if n % 2 else (arr[n // 2 - 1] + arr[n // 2]) / 2.0
    if n < 3:
        return med, 0.0, None
    mad = _median([abs(v - med) for v in arr])
    sigma = 1.4826 * mad
    thr = MAD_K * sigma if sigma > 0 else None
    return med, sigma, thr


def _median(values: list[float]) -> float:
    arr = sorted(float(v) for v in values)
    n = len(arr)
    return arr[n // 2] if n % 2 else (arr[n // 2 - 1] + arr[n // 2]) / 2.0


def regression_replace(
    temps: list[float],
    values: list[float],
    bad_mask: list[bool],
    degree: int = 2,
) -> list[float]:
    """Заполнение плохих точек полиномом по хорошим (порт regression_replace).

    Если хороших точек меньше degree+1 — медиана соседей (±2 точки).
    """
    from . import math_engine

    out = list(values)
    good = [i for i in range(len(values)) if not bad_mask[i] and math.isfinite(values[i]) and values[i] != OUTLIER_MARKER]
    if len(good) < max(2, degree + 1):
        for i in range(len(values)):
            if not bad_mask[i]:
                continue
            neigh = [
                float(values[j])
                for j in range(max(0, i - 2), min(len(values), i + 3))
                if j != i and math.isfinite(values[j]) and values[j] != OUTLIER_MARKER
            ]
            if neigh:
                out[i] = _median(neigh)
        return out
    deg = min(degree, len(good) - 1)
    coeffs = math_engine.poly_fit([temps[i] for i in good], [values[i] for i in good], deg)
    for i in range(len(values)):
        if bad_mask[i]:
            out[i] = math_engine.poly_val(coeffs, temps[i])
    return out


def smooth_curve_poly(
    temps: list[float],
    values: list[float],
    degree: int = 3,
    max_delta: float | None = None,
) -> list[float]:
    """Сглаживание кривой полиномом (порт smooth_curve_poly без protect_mask)."""
    from . import math_engine

    out = list(values)
    finite = [i for i in range(len(values)) if math.isfinite(values[i]) and values[i] != OUTLIER_MARKER]
    if len(finite) < max(2, degree + 1):
        return out
    deg = min(degree, len(finite) - 1)
    coeffs = math_engine.poly_fit([temps[i] for i in finite], [values[i] for i in finite], deg)
    for i in range(len(out)):
        if not math.isfinite(temps[i]):
            continue
        approx = math_engine.poly_val(coeffs, temps[i])
        if i not in finite:
            out[i] = approx
        elif max_delta is not None and abs(approx - out[i]) > max_delta:
            continue  # не ломаем хорошую точку
        else:
            out[i] = approx
    return out


def temp_correct(
    session: Session,
    measure_id: int,
    n: str,
    param: str = "fPpm",
    degree: int | None = None,
    smooth: bool = False,
) -> dict:
    """Коррекция выбросов температурной кривой (порт TempOutlier_Correction).

    MAD-детекция (|x − med| > 3·1.4826·MAD или маркер 100000) → заполнение
    полиномом (для F — 3-й степени, как в logic.py) → опциональное сглаживание.
    """
    column = CURVE_PARAM_COLUMNS.get(param)
    if column is None:
        raise ValueError(f"Неизвестный параметр кривой: {param}")
    rows = (
        session.query(PsidataTemp)
        .filter(PsidataTemp.measure_id == int(measure_id), PsidataTemp.n == str(n))
        .order_by(PsidataTemp.temp)
        .all()
    )
    if not rows:
        raise ValueError(f"Нет точек ТЧХ для замера {measure_id}, резонатор {n!r}")

    temps = [float(r.temp) for r in rows]
    values = [float(getattr(r, column)) for r in rows]
    med, sigma, thr = _mad_threshold(values)

    bad_mask = []
    for v in values:
        if v == OUTLIER_MARKER:
            bad_mask.append(True)
        elif thr is None:
            bad_mask.append(False)
        else:
            bad_mask.append(abs(v - med) > thr)

    if degree is None:
        degree = 3 if column == "f" else 2  # для F — 3-я степень (logic.py)
    corrected = regression_replace(temps, values, bad_mask, degree)
    if smooth:
        corrected = smooth_curve_poly(temps, corrected, degree=3, max_delta=0.3)

    outliers = [i for i, bad in enumerate(bad_mask) if bad]
    return {
        "measureId": int(measure_id),
        "n": str(n),
        "param": param,
        "temps": temps,
        "values": values,
        "corrected": corrected,
        "outliers": outliers,
        "median": med,
        "sigma": round(sigma, 6),
        "threshold": thr,
        "degree": degree,
        "smooth": smooth,
    }


# ===========================================================================
# Измерения электрических параметров — сессии замеров
# ===========================================================================

def elec_sessions(session: Session, limit: int = 500) -> dict:
    """Сессии замеров (KH7700 / TCH2200 / Saunders 250B) из psi_measure_id.

    Установка назначается детерминированно по measure_id (прототип
    MeasurementsView: цикл по трём установкам).
    """
    rows = (
        session.query(Psidata, PsiMeasureId)
        .join(PsiMeasureId, PsiMeasureId.measure_id == Psidata.measure_id)
        .order_by(Psidata.measure_id)
        .all()
    )
    sessions: dict[int, dict] = {}
    for row, measure in rows:
        s = sessions.setdefault(
            row.measure_id,
            {
                "measureId": row.measure_id,
                "spc": row.spc or "",
                "msk": row.msk or "",
                "date": row.date or "",
                "slotName": measure.program_type or "Прочее",
                "total": 0,
                "pass": 0,
                "machine": ELEC_MACHINES[row.measure_id % len(ELEC_MACHINES)],
            },
        )
        s["total"] += 1
        if (row.status or "") == "Годен":
            s["pass"] += 1
    out = sorted(sessions.values(), key=lambda s: s["measureId"], reverse=True)
    return {"count": len(out), "sessions": out[: max(1, min(int(limit), 2000))]}
