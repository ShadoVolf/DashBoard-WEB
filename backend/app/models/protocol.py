"""Протоколы и пары резонаторов.

Сверено с DashBoard_New:
- `psi_measure_protokol_id` — печатные протоколы (Archive_View/Archive_Data.py:2982-3028);
- `resonator_pairs_pool`, `resonator_pairs`, `resonator_pairs_log` — полные DDL
  в Resonator_Pairs/Pairs_DDL.py.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    Float,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base

# На SQLite автоинкремент работает только с INTEGER PRIMARY KEY,
# для MySQL остаётся BIGINT
PK_BIGINT = Integer().with_variant(BigInteger, "mysql")


class PsiMeasureProtokolId(Base):
    """Печатный протокол/паспорт (порт `psi_measure_protokol_id`)."""

    __tablename__ = "psi_measure_protokol_id"

    measure_protokol_id: Mapped[int] = mapped_column(
        "Measure_protokol_ID", Integer, primary_key=True, autoincrement=True
    )
    protokol_n: Mapped[str] = mapped_column("ProtokolN", String(100), default="")
    msk: Mapped[str] = mapped_column("MSK", String(64), default="")
    file: Mapped[str] = mapped_column("File", String(255), default="")
    measure_id: Mapped[int] = mapped_column("Measure_ID", Integer, index=True)
    data_r: Mapped[datetime] = mapped_column("dataR", DateTime, server_default=func.current_timestamp())
    count: Mapped[int] = mapped_column("Count", Integer, default=0)
    spc: Mapped[str] = mapped_column("Spc", String(255), default="")
    psi_type: Mapped[str] = mapped_column("psi_type", String(10), default="ОТК")
    lot_number: Mapped[str] = mapped_column("LotNumber", String(100), default="")
    dogovor: Mapped[str] = mapped_column("Dogovor", String(255), default="")
    customer: Mapped[str] = mapped_column("Customer", String(255), default="")
    make_date: Mapped[str] = mapped_column("MakeDate", String(50), default="")
    make_date1: Mapped[str] = mapped_column("MakeDate1", String(50), default="")


class PsiProtokolArchive(Base):
    """Снапшот строк протокола (порт `psi_protokol_archive`).

    Полная копия строки psidata на момент включения в протокол + Measure_Protokol_ID;
    повторная печать читает отсюда, а не из psidata (Protocol_Data.py).
    Веб-версия фиксирует те же числовые колонки, что Psidata.
    """

    __tablename__ = "psi_protokol_archive"

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    measure_protokol_id: Mapped[int] = mapped_column("Measure_Protokol_ID", Integer, index=True)
    measure_id: Mapped[int] = mapped_column("Measure_ID", Integer, index=True)
    n: Mapped[str] = mapped_column("N", String(64), default="", index=True)
    msk: Mapped[str] = mapped_column("MSK", String(64), default="")
    spc: Mapped[str] = mapped_column("Spc", String(255), default="")
    date: Mapped[str] = mapped_column("Date", String(50), default="")
    file: Mapped[str] = mapped_column("File", String(255), default="")

    f: Mapped[float] = mapped_column("F", Float, default=0.0)
    fs_ppm: Mapped[float] = mapped_column("Fs_Ppm", Float, default=0.0)
    fl_ppm: Mapped[float] = mapped_column("FL_Ppm", Float, default=0.0)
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
    extr_1: Mapped[float] = mapped_column("extr_1", Float, default=0.0)
    extr_2: Mapped[float] = mapped_column("extr_2", Float, default=0.0)
    spur: Mapped[float] = mapped_column("Spur", Float, default=0.0)

    def from_psidata(self, row) -> PsiProtokolArchive:
        """Копия значимых колонок строки Psidata (INSERT IGNORE-аналог _insert_df_ignore)."""
        for col in (
            "measure_id", "n", "msk", "spc", "date", "file", "f", "fs_ppm", "fl_ppm",
            "fmax", "fmin", "fptp", "slope", "mono", "mono_t", "turn_over", "r", "q",
            "c0", "cq", "l1", "rb", "rc_rb", "extr_1", "extr_2", "spur",
        ):
            setattr(self, col, getattr(row, col))
        return self


class ResonatorPairsPool(Base):
    """Пул свободных резонаторов для подбора пар (`resonator_pairs_pool`)."""

    __tablename__ = "resonator_pairs_pool"

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    measure_id: Mapped[int] = mapped_column(Integer, index=True)
    spc: Mapped[str] = mapped_column(String(255), default="", index=True)
    msk: Mapped[str] = mapped_column(String(255), default="")
    n_normalized: Mapped[str] = mapped_column(String(50), default="", index=True)
    position: Mapped[str] = mapped_column(String(50), default="")
    f_value: Mapped[float] = mapped_column(Float, default=0.0)
    r_value: Mapped[float] = mapped_column(Float, default=0.0)
    added_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    status: Mapped[str] = mapped_column(
        Enum("free", "used", name="pairs_pool_status"), default="free", index=True
    )
    pair_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class ResonatorPairs(Base):
    """Сформированная пара резонаторов (`resonator_pairs`)."""

    __tablename__ = "resonator_pairs"

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    measure_id_1: Mapped[int] = mapped_column(Integer)
    measure_id_2: Mapped[int] = mapped_column(Integer)
    n_1: Mapped[str] = mapped_column(String(50))
    n_2: Mapped[str] = mapped_column(String(50))
    spc_1: Mapped[str] = mapped_column(String(255), default="")
    spc_2: Mapped[str] = mapped_column(String(255), default="")
    msk_1: Mapped[str] = mapped_column(String(255), default="")
    msk_2: Mapped[str] = mapped_column(String(255), default="")
    f_1: Mapped[float] = mapped_column(Float, default=0.0)
    f_2: Mapped[float] = mapped_column(Float, default=0.0)
    delta_f: Mapped[float] = mapped_column(Float, default=0.0)
    delta_r: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    created_by: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class ResonatorPairsLog(Base):
    """Журнал операций подбора пар (`resonator_pairs_log`)."""

    __tablename__ = "resonator_pairs_log"

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    operation: Mapped[str] = mapped_column(String(100), default="")
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    created_by: Mapped[str] = mapped_column(String(100), default="")
