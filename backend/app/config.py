"""Настройки приложения.

Паттерн RoketBot config.py: приоритет значений os.environ > файл .env > дефолт.
.env ищется в каталоге backend/ (рядом с app/).
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


def _load_dotenv(path: Path) -> None:
    """Мини-парсер .env: KEY=VALUE, кавычки снимаются, уже заданные переменные не переопределяем."""
    if not path.is_file():
        return
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def _get(key: str, default: str = "") -> str:
    value = os.environ.get(key, "")
    return value if value != "" else default


def _get_int(key: str, default: int) -> int:
    try:
        return int(float(_get(key, str(default))))
    except ValueError:
        return default


def _get_float(key: str, default: float) -> float:
    try:
        return float(_get(key, str(default)))
    except ValueError:
        return default


def _get_bool(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw is None or raw == "":
        return default
    low = raw.strip().lower()
    if low in _TRUTHY:
        return True
    if low in _FALSY:
        return False
    return default


class Settings:
    """Статические настройки из переменных окружения."""

    def __init__(self) -> None:
        self.app_title = "DashBoard-WEB API"
        self.app_version = "0.1.0"
        self.host = _get("APP_HOST", "0.0.0.0")
        self.port = _get_int("APP_PORT", 8000)

        # --- База данных: полный URL имеет приоритет над сборкой из частей ---
        self.db_url = _get("DB_URL") or (
            "mysql+pymysql://{user}:{password}@{host}:{port}/{db}?charset=utf8mb4"
        ).format(
            user=_get("DB_USER", "xampp"),
            password=_get("DB_PASSWORD", ""),
            host=_get("DB_HOST", "127.0.0.1"),
            port=_get("DB_PORT", "3306"),
            db=_get("DB_NAME", "coordinator"),
        )
        self.sqlite_fallback_path = BASE_DIR / "data" / "dashboard_web.db"

        # --- Авторизация ---
        self.web_ui_password = _get("WEB_UI_PASSWORD", "")
        self.session_hours = _get_float("WEB_UI_SESSION_HOURS", 12.0)
        self.login_max_per_minute = _get_int("LOGIN_MAX_PER_MINUTE", 8)

        # --- LLM: AI-разбор свободных формулировок ассистента (issue #21,
        #     порт RoketBot config.py; OpenAI-совместимый API / LM Studio) ---
        self.llm_enabled = _get("LLM_ENABLED", "true").strip().lower() not in ("0", "false", "no", "off")
        self.llm_base_url = _get("LLM_BASE_URL", "http://127.0.0.1:1234")
        self.llm_model = _get("LLM_MODEL", "")
        self.llm_api_key = _get("LLM_API_KEY")
        self.llm_timeout = _get_float("LLM_TIMEOUT", 60.0)
        self.llm_temperature = _get_float("LLM_TEMPERATURE", 0.2)
        self.llm_max_tokens = _get_int("LLM_MAX_TOKENS", 512)

        # --- Развёртывание ---
        self.run_migrations = _get_bool("RUN_MIGRATIONS", True)
        self.seed_on_start = _get_bool("SEED_ON_START", True)
        self.cors_origins = [
            o.strip() for o in _get("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
            if o.strip()
        ]


SETTINGS = Settings()


@cache
def session_ttl_seconds() -> int:
    """TTL cookie-сессии в секундах (минимум 1)."""
    return max(1, int(SETTINGS.session_hours * 3600))
