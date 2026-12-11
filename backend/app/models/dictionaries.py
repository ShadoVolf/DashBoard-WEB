"""Справочники: типы резонаторов, корпуса, ТУ, температурные профили.

Сверено с DashBoard_New:
- `resonatortype` (Type), `korpus` (Korpus), `tu` (TUNAME) — SpecEditor/logic.py:765-804;
- `temperatureprofile`: ID, Name, Temperatures, code, IntervalName;
- `profiledata`: N, Temperature, Name, Time, ProfileIndex
  (PSI_Specification/Temperature_profile/Temp_profile_data.py).
"""

from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base


class ResonatorType(Base):
    """Справочник типов резонаторов (таблица `resonatortype`)."""

    __tablename__ = "resonatortype"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column("Type", String(255))


class Korpus(Base):
    """Справочник корпусов (таблица `korpus`)."""

    __tablename__ = "korpus"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    korpus: Mapped[str] = mapped_column("Korpus", String(255))


class Tu(Base):
    """Справочник ТУ (таблица `tu`)."""

    __tablename__ = "tu"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    tu_name: Mapped[str] = mapped_column("TUNAME", String(255))


class TemperatureProfile(Base):
    """Температурный профиль (таблица `temperatureprofile`)."""

    __tablename__ = "temperatureprofile"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column("Name", String(255), unique=True, index=True)
    temperatures: Mapped[str] = mapped_column("Temperatures", String(2000), default="")
    code: Mapped[str] = mapped_column("code", String(50), default="")
    interval_name: Mapped[str] = mapped_column("IntervalName", String(100), default="")


class ProfileData(Base):
    """Точки температурного профиля (таблица `profiledata`)."""

    __tablename__ = "profiledata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    n: Mapped[int] = mapped_column("N", Integer, default=0)
    temperature: Mapped[float] = mapped_column("Temperature", Float)
    name: Mapped[str] = mapped_column("Name", String(255), index=True)
    time: Mapped[int] = mapped_column("Time", Integer, default=0)
    profile_index: Mapped[int] = mapped_column(
        "ProfileIndex", Integer, ForeignKey("temperatureprofile.ID"), index=True
    )
