"""Слой доступа к данным.

Паттерн RoketBot db.py + фолбэк: MySQL является целевой СУБД; если она
недоступна — автоматически поднимается SQLite-фолбэк в backend/data/.
Движок создаётся лениво, после сбоя MySQL попытка повторяется раз в 60 c.
"""

from __future__ import annotations

import logging
import threading
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import SETTINGS

log = logging.getLogger("dashboard.db")

_ENGINE_RETRY_AFTER = 60.0

_engine: Engine | None = None
_engine_failed_at: float = 0.0
_engine_lock = threading.Lock()
# Какой драйвер активен: "mysql" | "sqlite" | None (ещё не подключались)
driver: str | None = None


class Base(DeclarativeBase):
    """Базовый класс ORM-моделей."""


def _sqlite_fallback_url() -> str:
    SETTINGS.sqlite_fallback_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{SETTINGS.sqlite_fallback_path}"


def _mysql_engine() -> Engine | None:
    """Попытка создать MySQL-движок с реальной проверкой подключения (SELECT 1)."""
    kwargs: dict = {"future": True, "pool_pre_ping": True, "pool_recycle": 3600, "pool_timeout": 15}
    if SETTINGS.db_url.startswith("mysql"):
        kwargs["connect_args"] = {"connect_timeout": 10, "read_timeout": 120, "write_timeout": 120}
    engine = create_engine(SETTINGS.db_url, **kwargs)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return engine


def get_engine() -> Engine | None:
    """Активный движок: MySQL, при её недоступности — SQLite-фолбэк.

    После сбоя MySQL повторная попытка выполняется не чаще раза в 60 c,
    в промежутке отдаётся SQLite-движок.
    """
    global _engine, _engine_failed_at, driver

    is_mysql = SETTINGS.db_url.startswith("mysql")
    with _engine_lock:
        if _engine is not None:
            return _engine
        if not is_mysql:
            url = SETTINGS.db_url
            _engine = create_engine(url, future=True)
            driver = "sqlite" if url.startswith("sqlite") else url.split(":", 1)[0]
            return _engine
        now = time.time()
        if _engine_failed_at and now - _engine_failed_at < _ENGINE_RETRY_AFTER:
            return _fallback_engine()
        try:
            _engine = _mysql_engine()
            driver = "mysql"
            log.info("Подключение к MySQL установлено: %s", _mask_url(SETTINGS.db_url))
            return _engine
        except Exception as exc:  # noqa: BLE001 — любая ошибка подключения означает фолбэк
            _engine_failed_at = time.time()
            log.warning("MySQL недоступна (%s) — используется SQLite-фолбэк", exc)
            return _fallback_engine()


def _fallback_engine() -> Engine:
    global _engine, driver
    if _engine is None:
        _engine = create_engine(_sqlite_fallback_url(), future=True)
        driver = "sqlite"
    return _engine


def reset_engine() -> None:
    """Сбросить активный движок (используется тестами для изоляции на временном файле)."""
    global _engine, _engine_failed_at, driver
    with _engine_lock:
        if _engine is not None:
            _engine.dispose()
        _engine = None
        _engine_failed_at = 0.0
        driver = None


def promote_fallback() -> Engine:
    """Принудительно переключиться на SQLite-фолбэк (используется тестами и при явном sqlite URL)."""
    global _engine, driver
    with _engine_lock:
        if _engine is None or not str(_engine.url).startswith("sqlite"):
            if _engine is not None:
                _engine.dispose()
            _engine = None
        _engine = _fallback_engine()
        return _engine


def _mask_url(url: str) -> str:
    """Скрыть пароль в строке подключения для логов."""
    if "@" in url and "://" in url:
        scheme, rest = url.split("://", 1)
        creds, _, host = rest.rpartition("@")
        user = creds.split(":", 1)[0]
        return f"{scheme}://{user}:***@{host}"
    return url


def active_url_masked() -> str:
    """Строка подключения активного движка (для /api/health), пароль замаскирован."""
    engine = get_engine()
    return _mask_url(str(engine.url)) if engine is not None else "нет"


def db_available() -> bool:
    return get_engine() is not None


def make_session() -> Session:
    """Новая SQLAlchemy-сессия (закрыть обязательно)."""
    engine = get_engine()
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    return factory()


def db_status() -> dict:
    """Состояние БД для /api/health."""
    engine = get_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        connected = True
    except Exception:  # noqa: BLE001
        connected = False
    return {
        "driver": driver,
        "connected": connected,
        "target": active_url_masked(),
    }
