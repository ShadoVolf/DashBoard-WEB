"""Измерения: заголовок замера, построчные результаты, точки ТЧХ.

Сверено с DashBoard_New:
- `psi_measure_id` — заголовок замера/партии (Temperature_Measure/Save_To_mySql.py,
  Protocol_Manager/Protocol_Data.py ensure_order_columns, Virtual_Data.py);
- `psidata` — строка на резонатор; в реальной БД имена параметрических колонок
  задаются `psidata_map_table` (встречаются дефисы: 'F0-Fl', 'Rmax-Rmin');
  веб-версия фиксирует числовые колонки с ASCII-именами: F (точность настройки,
  ppm), R, Q, C0, Cq (C1), L (L1), Rb, Rc_Rb, Mono, extr_1/extr_2 (Tmax/Tmin);
- `psidatatemp` — точки температурной зависимости (ResonatorGraph/logic.py:282):
  Measure_ID, N, Temp, F, FL, R, Mono, Q, C0, Cq, Rb, L, File.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base

# На SQLite автоинкремент работает только с INTEGER PRIMARY KEY,
# для MySQL остаётся BIGINT
PK_BIGINT = Integer().with_variant(BigInteger, "mysql")


class PsiMeasureId(Base):
    """Заголовок замера/партии (порт `psi_measure_id`)."""

    __tablename__ = "psi_measure_id"

    measure_id: Mapped[int] = mapped_column("MeasureID", Integer, primary_key=True, autoincrement=True)
    msk: Mapped[str] = mapped_column("MSK", String(64), default="", index=True)  # номер партии
    protokol_n: Mapped[str] = mapped_column("ProtokolN", String(100), default="")
    file: Mapped[str] = mapped_column("File", String(255), default="")
    file_id: Mapped[str] = mapped_column("File_ID", String(64), default="")
    program_type: Mapped[str] = mapped_column("Program_Type", String(64), default="")
    operator: Mapped[str] = mapped_column("Operator", String(100), default="")
    archive_flag: Mapped[bool] = mapped_column("archive_flag", Boolean, default=False)
    notes: Mapped[str] = mapped_column("Notes", String(200), default="")
    # миграционные колонки из ensure_order_columns (Protocol_Data.py)
    lot_number: Mapped[str] = mapped_column("LotNumber", String(100), default="")
    dogovor: Mapped[str] = mapped_column("Dogovor", String(255), default="")
    customer: Mapped[str] = mapped_column("Customer", String(255), default="")
    make_date: Mapped[str] = mapped_column("MakeDate", String(50), default="")
    make_date1: Mapped[str] = mapped_column("MakeDate1", String(50), default="")


class Psidata(Base):
    """Строка результата замера резонатора (порт `psidata`)."""

    __tablename__ = "psidata"

    id: Mapped[int] = mapped_column("ID", PK_BIGINT, primary_key=True, autoincrement=True)
    measure_id: Mapped[int] = mapped_column("Measure_ID", Integer, index=True)
    n: Mapped[str] = mapped_column("N", String(64), default="", index=True)  # номер резонатора
    msk: Mapped[str] = mapped_column("MSK", String(64), default="", index=True)
    spc: Mapped[str] = mapped_column("Spc", String(255), default="", index=True)
    date: Mapped[str] = mapped_column("Date", String(50), default="")
    file: Mapped[str] = mapped_column("File", String(255), default="")
    psi_type: Mapped[str] = mapped_column("psi_type", String(10), default="ПСИ")
    status: Mapped[str] = mapped_column("Status", String(50), default="")
    status2: Mapped[str] = mapped_column("Status2", String(50), default="")
    anomal_status: Mapped[str] = mapped_column("Anomal_Status", String(50), default="")
    virtual_data: Mapped[bool] = mapped_column("Virtual_Data", Boolean, default=False)
    ko: Mapped[bool] = mapped_column("KO", Boolean, default=False)
    ko_f: Mapped[bool] = mapped_column("KO_F", Boolean, default=False)
    filtr_freq: Mapped[float] = mapped_column("Filtr_Freq", Float, default=0.0)
    ftgk: Mapped[float] = mapped_column("Ftgk", Float, default=0.0)
    rtgk: Mapped[float] = mapped_column("Rtgk", Float, default=0.0)

    # --- Расчётные параметры (см. psidata_map_table; F — точность настройки в ppm) ---
    f: Mapped[float] = mapped_column("F", Float, default=0.0)
    fs_ppm: Mapped[float] = mapped_column("Fs_Ppm", Float, default=0.0)  # CSV: Fs_ppm
    fl_ppm: Mapped[float] = mapped_column("FL_Ppm", Float, default=0.0)  # CSV: Fl_ppm
    fmax: Mapped[float] = mapped_column("Fmax", Float, default=0.0)
    fmin: Mapped[float] = mapped_column("Fmin", Float, default=0.0)
    fptp: Mapped[float] = mapped_column("Fptp", Float, default=0.0)
    slope: Mapped[float] = mapped_column("Slope", Float, default=0.0)
    mono: Mapped[float] = mapped_column("Mono", Float, default=0.0)
    mono_t: Mapped[float] = mapped_column("MonoT", Float, default=0.0)
    turn_over: Mapped[float] = mapped_column("TurnOver_1", Float, default=0.0)
    r: Mapped[float] = mapped_column("R", Float, default=0.0)
    q: Mapped[float] = mapped_column("Q", Float, default=0.0)
    c0: Mapped[float] = mapped_column("C0", Float, default=0.0)
    cq: Mapped[float] = mapped_column("Cq", Float, default=0.0)
    l1: Mapped[float] = mapped_column("L", Float, default=0.0)
    rb: Mapped[float] = mapped_column("Rb", Float, default=0.0)
    rc_rb: Mapped[float] = mapped_column("Rc_Rb", Float, default=0.0)
    extr_1: Mapped[float] = mapped_column("extr_1", Float, default=0.0)  # Tmax
    extr_2: Mapped[float] = mapped_column("extr_2", Float, default=0.0)  # Tmin
    spur: Mapped[float] = mapped_column("Spur", Float, default=0.0)


class PsidataTemp(Base):
    """Точка температурной зависимости ТЧХ (порт `psidatatemp`)."""

    __tablename__ = "psidatatemp"

    record_id: Mapped[int] = mapped_column("RecordId", PK_BIGINT, primary_key=True, autoincrement=True)
    measure_id: Mapped[int] = mapped_column("Measure_ID", Integer, index=True)
    n: Mapped[str] = mapped_column("N", String(64), default="", index=True)
    temp: Mapped[float] = mapped_column("Temp", Float, default=0.0)
    f: Mapped[float] = mapped_column("F", Float, default=0.0)  # Гц (или ppm в калиброванных данных)
    fl: Mapped[float] = mapped_column("FL", Float, default=0.0)
    r: Mapped[float] = mapped_column("R", Float, default=0.0)
    mono: Mapped[float] = mapped_column("Mono", Float, default=0.0)
    q: Mapped[float] = mapped_column("Q", Float, default=0.0)
    c0: Mapped[float] = mapped_column("C0", Float, default=0.0)
    cq: Mapped[float] = mapped_column("Cq", Float, default=0.0)
    rb: Mapped[float] = mapped_column("Rb", Float, default=0.0)
    l1: Mapped[float] = mapped_column("L", Float, default=0.0)
    file: Mapped[str] = mapped_column("File", String(255), default="")
