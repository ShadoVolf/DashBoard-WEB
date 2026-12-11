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
