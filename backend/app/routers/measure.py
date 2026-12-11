"""REST-эндпоинты измерений (issue #19): Ч3-85/6, стенд РТ, виртуальный замер, профили."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .. import db
from ..services import measure_engine, measure_service

router = APIRouter(tags=["measure"])


def _operator(request: Request) -> str:
    auth = getattr(request.state, "auth", None) or {}
    return auth.get("username", "") or "unknown"


# --------------------------------------------------------------------------
# Ч3-85/6
# --------------------------------------------------------------------------

class FreqAnalyzeRequest(BaseModel):
    """Расчёт по загруженным отсчётам частоты (Гц)."""

    samples: list[float] = Field(default_factory=list)
    nominalHz: float = 10_000_000
    window: int = Field(15, ge=2, le=200)
    polyDeg: int = Field(2, ge=1, le=5)
    thresholdPpm: float = Field(1.0, gt=0.0, le=100.0)


class FreqSimulateRequest(BaseModel):
    """Симуляция кривой выбега частоты (режим без прибора)."""

    nominalHz: float = 10_000_000
    count: int = Field(40, ge=5, le=500)
    driftPpm: float = -45.0
    noisePpm: float = Field(0.45, ge=0.0, le=10.0)
    glitch: bool = True
    seed: int | None = None


@router.post("/measure/freq/analyze")
def freq_analyze(body: FreqAnalyzeRequest) -> dict:
    """Невязки, монотонность и выбросы Ч3-85/6 (порт FrequencyMeasure)."""
    if not body.samples:
        raise HTTPException(status_code=400, detail="Не переданы отсчёты частоты")
    return measure_service.freq_analyze(
        body.samples,
        body.nominalHz,
        window=body.window,
        poly_deg=body.polyDeg,
        threshold_ppm=body.thresholdPpm,
    )


@router.post("/measure/freq/simulate")
def freq_simulate(body: FreqSimulateRequest) -> dict:
    """Сгенерировать отсчёты выбега частоты (симуляция VISA/COM-опроса)."""
    samples = measure_service.freq_simulate(
        body.nominalHz,
        count=body.count,
        drift_ppm=body.driftPpm,
        noise_ppm=body.noisePpm,
        glitch=body.glitch,
        seed=body.seed,
    )
    return {"nominalHz": body.nominalHz, "count": len(samples), "samples": samples}


@router.get("/measure/freq/config")
def freq_config() -> dict:
    """Условия приёмки и параметры опроса Ч3-85/6 (FrequencyMeasure/config.py)."""
    return {
        "device": measure_engine.FREQ_DEVICE_DEFAULTS,
        "measurement": measure_engine.FREQ_MEASUREMENT_DEFAULTS,
        "acceptance": measure_engine.FREQ_ACCEPTANCE_DEFAULTS,
    }


# --------------------------------------------------------------------------
# Стенд РТ
# --------------------------------------------------------------------------

@router.get("/measure/rt/params")
def rt_params(spec: str = Query(..., description="имя или ID спецификации")) -> dict:
    """Параметры стенда РТ (Imax/Iust/Uust_1/DF_Time_1) из спецификации."""
    with db.make_session() as session:
        try:
            return measure_service.rt_params(session, spec)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


class RtRunRequest(BaseModel):
    """Прогон на стенде РТ (симуляция разогрева)."""

    spec: str
    durationMin: float = Field(30.0, ge=1.0, le=180.0)
    stepMin: float = Field(0.5, ge=0.1, le=5.0)


@router.post("/measure/rt/run")
def rt_run(body: RtRunRequest) -> dict:
    """Ход измерения РТ: переходные кривые ΔF(t), I(t), U(t) и параметры."""
    with db.make_session() as session:
        try:
            return measure_service.rt_run(session, body.spec, body.durationMin, body.stepMin)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


# --------------------------------------------------------------------------
# Виртуальный замер
# --------------------------------------------------------------------------

@router.get("/measure/virtual/settings")
def virtual_settings() -> dict:
    """Настройки генерации по умолчанию (virtual_settings.json)."""
    return measure_service.VIRTUAL_SETTINGS_DEFAULTS


class VirtualCreateRequest(BaseModel):
    """Формирование виртуального замера (порт Virtual_Measure)."""

    spc: str
    msk: str = "VIRT-2026-01"
    count: int = Field(16, ge=1, le=200)
    maxDeltaPercent: float = Field(0.8, gt=0.0, le=50.0)
    maxDeltaAbsolute: float = Field(0.15, gt=0.0, le=100.0)
    useAbsolute: bool = False
    preserveStatus: bool = True
    maxAttempts: int = Field(64, ge=1, le=1024)


@router.post("/measure/virtual/create")
def virtual_create(body: VirtualCreateRequest, request: Request) -> dict:
    """Сгенерировать партию и записать в psidata (virtual_data=1)."""
    settings = {
        "variance": {
            "maxDeltaPercent": body.maxDeltaPercent,
            "maxDeltaAbsolute": body.maxDeltaAbsolute,
            "useAbsolute": body.useAbsolute,
            "preserveStatus": body.preserveStatus,
            "maxAttempts": body.maxAttempts,
        }
    }
    with db.make_session() as session:
        try:
            return measure_service.virtual_create(
                session, body.spc, body.msk, body.count, settings, operator=_operator(request)
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


# --------------------------------------------------------------------------
# Температурные профили и коррекция выбросов
# --------------------------------------------------------------------------

@router.get("/measure/temp/profiles")
def temp_profiles() -> dict:
    """Температурные профили ПСИ (temperatureprofile + profiledata)."""
    with db.make_session() as session:
        return measure_service.temp_profiles(session)


class TempCorrectRequest(BaseModel):
    """Коррекция выбросов температурной кривой (порт TempOutlier_Correction)."""

    measureId: int
    n: str
    param: str = "fPpm"
    degree: int | None = Field(None, ge=1, le=5)
    smooth: bool = False


@router.post("/measure/temp/correct")
def temp_correct(body: TempCorrectRequest) -> dict:
    """MAD-детекция выбросов и полиномиальное заполнение плохих точек."""
    with db.make_session() as session:
        try:
            return measure_service.temp_correct(
                session, body.measureId, body.n, body.param, body.degree, body.smooth
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


# --------------------------------------------------------------------------
# Измерения электрических параметров
# --------------------------------------------------------------------------

@router.get("/measure/elec/sessions")
def elec_sessions(limit: int = Query(500, ge=1, le=2000)) -> dict:
    """Сессии замеров электрических параметров (KH7700/TCH2200/Saunders)."""
    with db.make_session() as session:
        return measure_service.elec_sessions(session, limit)
