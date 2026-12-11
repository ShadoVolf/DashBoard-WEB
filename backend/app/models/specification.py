"""Спецификации: таблица, журнал, корзина, справочник норм.

Сверено с DashBoard_New:
- `specification` — центральная таблица (SpecEditor/logic.py, constants.py); в живой БД
  ~250 колонок с динамической схемой. Веб-версия фиксирует поля, используемые
  веб-модулями, и norms-группы Fr/Fs/FL/R/C0/C1/L1/Q (+Mono, RcRb).
  Соответствие норм реальным колонкам: Fr → Fmin/Fmax (точность настройки, ppm),
  C1 → Cqmin/Cqmax (динамическая ёмкость), L1 → Lmin/Lmax, Mono → Mmin/Mmax,
  RcRb → Rc_Rbmin/Rc_Rbmax (specification + spc_map_table).
  Норма «не задана» в DashBoard_New кодируется строкой "no" → здесь NULL.
- `specification_log` — DDL в SpecEditor/logic.py:79-90
  (ID, Action, SpecName, Changes, UserLogin, DateTime).
- `specification_trash` — DDL в SpecEditor/logic.py:92-106 (снимок строки JSON).
- `spc_map_table` — карта параметров (Assistant/spc_map_fallback.py): Use/Max/Min —
  имена колонок спецификации, Code — код брака, Round — округление, Order — порядок вывода.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base

# На SQLite автоинкремент работает только с INTEGER PRIMARY KEY,
# для MySQL остаётся BIGINT
PK_BIGINT = Integer().with_variant(BigInteger, "mysql")

# Порядок параметров норм (совпадает с порядком во фронте: Fr/Fs/FL/R/C0/C1/L1/Q + доп.)
NORM_PARAMS: tuple[str, ...] = ("Fr", "Fs", "FL", "R", "C0", "C1", "L1", "Q", "Mono", "RcRb")


class Specification(Base):
    """Спецификация резонатора (порт таблицы `specification`)."""

    __tablename__ = "specification"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column("Name", String(255), unique=True, index=True)
    name_r: Mapped[str] = mapped_column("NameR", String(255), default="")  # тип резонатора
    spc_code: Mapped[str] = mapped_column("Spc_Code", String(100), default="")
    nominal: Mapped[str] = mapped_column("Nominal", String(100), default="")
    nominal_hz: Mapped[float] = mapped_column("Nominal_Hz", Float, default=0.0)
    profile: Mapped[str] = mapped_column("Profile", String(255), default="")  # → temperatureprofile.Name
    load_type: Mapped[str] = mapped_column("LoadType", String(50), default="")
    load_value: Mapped[float] = mapped_column("Loadvalue", Float, default=0.0)  # пФ
    tu: Mapped[str] = mapped_column("TU", String(255), default="")
    korpus: Mapped[str] = mapped_column("Type", String(100), default="")  # → korpus.Korpus
    power: Mapped[float] = mapped_column("Power", Float, default=0.0)  # мкВт
    garmonica: Mapped[int] = mapped_column("Garmonica", Integer, default=1)
    tnastr: Mapped[float] = mapped_column("Tnastr", Float, default=25.0)  # опорная T
    t_min_limit: Mapped[float] = mapped_column("Tmin", Float, default=-60.0)
    t_max_limit: Mapped[float] = mapped_column("Tmax", Float, default=85.0)
    poly_degree: Mapped[int] = mapped_column("polinom", Integer, default=3)
    multy: Mapped[bool] = mapped_column("Multy", Boolean, default=False)

    # --- Нормы: <P>_use / <P>_min / <P>_max / <P>_code ---
    fr_use: Mapped[bool] = mapped_column("Fr_Use", Boolean, default=False)
    fr_min: Mapped[float | None] = mapped_column("Fr_Min", Float, nullable=True)
    fr_max: Mapped[float | None] = mapped_column("Fr_Max", Float, nullable=True)
    fr_code: Mapped[str | None] = mapped_column("Fr_Code", String(20), nullable=True)

    fs_use: Mapped[bool] = mapped_column("Fs_Use", Boolean, default=False)
    fs_min: Mapped[float | None] = mapped_column("Fs_Min", Float, nullable=True)
    fs_max: Mapped[float | None] = mapped_column("Fs_Max", Float, nullable=True)
    fs_code: Mapped[str | None] = mapped_column("Fs_Code", String(20), nullable=True)

    fl_use: Mapped[bool] = mapped_column("FL_Use", Boolean, default=False)
    fl_min: Mapped[float | None] = mapped_column("FL_Min", Float, nullable=True)
    fl_max: Mapped[float | None] = mapped_column("FL_Max", Float, nullable=True)
    fl_code: Mapped[str | None] = mapped_column("FL_Code", String(20), nullable=True)

    r_use: Mapped[bool] = mapped_column("R_Use", Boolean, default=False)
    r_min: Mapped[float | None] = mapped_column("R_Min", Float, nullable=True)
    r_max: Mapped[float | None] = mapped_column("R_Max", Float, nullable=True)
    r_code: Mapped[str | None] = mapped_column("R_Code", String(20), nullable=True)

    c0_use: Mapped[bool] = mapped_column("C0_Use", Boolean, default=False)
    c0_min: Mapped[float | None] = mapped_column("C0_Min", Float, nullable=True)
    c0_max: Mapped[float | None] = mapped_column("C0_Max", Float, nullable=True)
    c0_code: Mapped[str | None] = mapped_column("C0_Code", String(20), nullable=True)

    c1_use: Mapped[bool] = mapped_column("C1_Use", Boolean, default=False)
    c1_min: Mapped[float | None] = mapped_column("C1_Min", Float, nullable=True)
    c1_max: Mapped[float | None] = mapped_column("C1_Max", Float, nullable=True)
    c1_code: Mapped[str | None] = mapped_column("C1_Code", String(20), nullable=True)

    l1_use: Mapped[bool] = mapped_column("L1_Use", Boolean, default=False)
    l1_min: Mapped[float | None] = mapped_column("L1_Min", Float, nullable=True)
    l1_max: Mapped[float | None] = mapped_column("L1_Max", Float, nullable=True)
    l1_code: Mapped[str | None] = mapped_column("L1_Code", String(20), nullable=True)

    q_use: Mapped[bool] = mapped_column("Q_Use", Boolean, default=False)
    q_min: Mapped[float | None] = mapped_column("Q_Min", Float, nullable=True)
    q_max: Mapped[float | None] = mapped_column("Q_Max", Float, nullable=True)
    q_code: Mapped[str | None] = mapped_column("Q_Code", String(20), nullable=True)

    mono_use: Mapped[bool] = mapped_column("Mono_Use", Boolean, default=False)
    mono_min: Mapped[float | None] = mapped_column("Mono_Min", Float, nullable=True)
    mono_max: Mapped[float | None] = mapped_column("Mono_Max", Float, nullable=True)
    mono_code: Mapped[str | None] = mapped_column("Mono_Code", String(20), nullable=True)

    rcrb_use: Mapped[bool] = mapped_column("RcRb_Use", Boolean, default=False)
    rcrb_min: Mapped[float | None] = mapped_column("RcRb_Min", Float, nullable=True)
    rcrb_max: Mapped[float | None] = mapped_column("RcRb_Max", Float, nullable=True)
    rcrb_code: Mapped[str | None] = mapped_column("RcRb_Code", String(20), nullable=True)

    # --- Опции вывода (реальные колонки: BD, PrintProtokol, PrintGraph, Anomal, Spur_Use) ---
    bd_save: Mapped[bool] = mapped_column("BD", Boolean, default=False)
    print_protocol: Mapped[bool] = mapped_column("PrintProtokol", Boolean, default=False)
    print_graph: Mapped[bool] = mapped_column("PrintGraph", Boolean, default=False)
    anomal_filter: Mapped[bool] = mapped_column("Anomal", Boolean, default=False)
    spur_use: Mapped[bool] = mapped_column("Spur_Use", Boolean, default=False)
    spur_max_db: Mapped[float | None] = mapped_column("Spur_MaxDb", Float, nullable=True)

    # --- Параметры РТ (реальные колонки Imax/Iust/Uust_1/DF_Time_1) ---
    imax: Mapped[float | None] = mapped_column("Imax", Float, nullable=True)
    iust: Mapped[float | None] = mapped_column("Iust", Float, nullable=True)
    uust_1: Mapped[float | None] = mapped_column("Uust_1", Float, nullable=True)
    df_time_1: Mapped[float | None] = mapped_column("DF_Time_1", Float, nullable=True)

    # --- Корзина (мягкое удаление, как specification_trash в DashBoard_New) ---
    deleted: Mapped[bool] = mapped_column("Deleted", Boolean, default=False, index=True)
    deleted_by: Mapped[str | None] = mapped_column("Deleted_By", String(255), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column("Deleted_At", DateTime, nullable=True)

    def norms_dict(self) -> dict[str, dict]:
        """Нормы в виде {param: {min, max, use, code}} для API/фронта."""
        out: dict[str, dict] = {}
        for p in NORM_PARAMS:
            attr = "rcrb" if p == "RcRb" else p.lower()
            out[p] = {
                "min": getattr(self, f"{attr}_min"),
                "max": getattr(self, f"{attr}_max"),
                "use": bool(getattr(self, f"{attr}_use")),
                "code": getattr(self, f"{attr}_code"),
            }
        return out


class SpecLog(Base):
    """Журнал действий со спецификациями (порт `specification_log`)."""

    __tablename__ = "specification_log"

    id: Mapped[int] = mapped_column("ID", PK_BIGINT, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column("Action", String(20), index=True)  # CREATE/UPDATE/DELETE/RESTORE
    spec_name: Mapped[str] = mapped_column("SpecName", String(255), index=True)
    changes: Mapped[str] = mapped_column("Changes", Text, default="")
    user_login: Mapped[str] = mapped_column("UserLogin", String(255), index=True)
    date_time: Mapped[datetime] = mapped_column(
        "DateTime", DateTime, server_default=func.current_timestamp(), index=True
    )


class SpecTrash(Base):
    """Корзина спецификаций: снимок удалённой строки (порт `specification_trash`)."""

    __tablename__ = "specification_trash"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    spec_name: Mapped[str] = mapped_column("SpecName", String(255), index=True)
    original_data: Mapped[str] = mapped_column("OriginalData", Text)  # JSON всей строки
    deleted_by: Mapped[str] = mapped_column("DeletedBy", String(255))
    deleted_at: Mapped[datetime] = mapped_column("DeletedAt", DateTime, server_default=func.current_timestamp())
    restored_at: Mapped[datetime | None] = mapped_column("RestoredAt", DateTime, nullable=True)
    restored_by: Mapped[str | None] = mapped_column("RestoredBy", String(255), nullable=True)


class SpcMap(Base):
    """Справочник параметров норм (порт `spc_map_table`)."""

    __tablename__ = "spc_map_table"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    parameter_name: Mapped[str] = mapped_column("Parameter_Name", String(64))
    use: Mapped[str] = mapped_column("Use", String(64), default="")  # имя bool-колонки
    max_col: Mapped[str] = mapped_column("Max", String(64), default="")
    min_col: Mapped[str] = mapped_column("Min", String(64), default="")
    note: Mapped[str] = mapped_column("Note", String(255), default="")
    note_mini: Mapped[str] = mapped_column("Note_mini", String(255), default="")
    code: Mapped[str] = mapped_column("Code", String(64), default="")
    round_digits: Mapped[int] = mapped_column("Round", Integer, default=2)
    order_no: Mapped[int] = mapped_column("Order", Integer, default=0)
