"""Схемы спецификаций (совпадают с интерфейсом Specification фронтенда)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class NormRange(BaseModel):
    min: float | None = None
    max: float | None = None
    use: bool = False
    code: str | None = None


class RtParams(BaseModel):
    """Параметры РТ-стенда (реальные колонки Imax/Iust/Uust_1/DF_Time_1)."""

    iMax: float | None = None
    iUst: float | None = None
    uUst1: float | None = None
    dfTime1Ppm: float | None = None


class SpecIn(BaseModel):
    name: str = Field(max_length=255)
    nameR: str = ""
    spcCode: str = ""
    nominal: str = ""
    nominalHz: float = 0.0
    profile: str = ""
    loadType: str = ""
    loadValuePf: float = 0.0
    tu: str = ""
    corpus: str = ""
    powerUw: float = 0.0
    garmonica: int = 1
    tNastr: float = 25.0
    tMinLimit: float = -60.0
    tMaxLimit: float = 85.0
    polyDegree: int = 3
    norms: dict[str, NormRange] | None = None  # None = не менять (клонирование)
    bdSave: bool = False
    printProtocol: bool = False
    printGraph: bool = False
    anomalFilter: bool = False
    spurUse: bool = False
    spurMaxDb: float | None = None
    rtParams: RtParams | None = None


class SpecOut(SpecIn):
    id: int
    deleted: bool = False


class CloneRequest(BaseModel):
    new_name: str = Field(max_length=255)


class SpecLogOut(BaseModel):
    id: int
    action: str
    specName: str
    changes: str
    userLogin: str
    dateTime: str
