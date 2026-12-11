"""FastAPI-приложение DashBoard-WEB.

Паттерн RoketBot webapp.py:
- фабрика create_app();
- middleware-авторизация по cookie с белым списком публичных путей;
- /api/health публичный, всё остальное /api/* — 401 JSON без редиректа;
- раздача собранного фронтенда (frontend/dist), если он есть.

Стартовая инициализация: применение миграций Alembic (при сбое — create_all)
и наполнение пустой БД dev-сидами.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .config import BASE_DIR, SETTINGS
from .routers import archive, assistant, auth, docs, health, measure, pairs, protocols, specs, stats, tchx
from .services import auth_service, seeds

log = logging.getLogger("dashboard.main")

# Публичные GET-эндпоинты (как PUBLIC_GET_API в RoketBot)
PUBLIC_GET_API = {"/api/health"}
PUBLIC_PREFIXES = ("/api/auth", "/docs", "/redoc", "/openapi.json")


def ensure_schema() -> dict:
    """Миграции Alembic → при сбое create_all; затем сиды (если включено)."""
    engine = db.get_engine()
    from . import models  # noqa: F401 — регистрация всех моделей в Base.metadata
    from .db import Base

    migrations_used = False
    if SETTINGS.run_migrations:
        try:
            _run_alembic_upgrade(engine)
            migrations_used = True
        except Exception as exc:  # noqa: BLE001
            log.warning("Alembic недоступен (%s) — схема создаётся через create_all", exc)
    if not migrations_used:
        Base.metadata.create_all(engine)

    seeded = None
    if SETTINGS.seed_on_start:
        with db.make_session() as session:
            seeded = seeds.seed_if_empty(session)
    return {"migrations": "alembic" if migrations_used else "create_all", "seeded": seeded}


def _run_alembic_upgrade(engine) -> None:
    from alembic.config import Config

    from alembic import command

    ini_path = BASE_DIR / "alembic.ini"
    cfg = Config(str(ini_path)) if ini_path.is_file() else Config()
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", str(engine.url))
    command.upgrade(cfg, "head")


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            ensure_schema()
        except Exception as exc:  # noqa: BLE001 — приложение поднимается и без БД
            log.error("Инициализация БД не удалась: %s", exc)
        yield

    app = FastAPI(title=SETTINGS.app_title, version=SETTINGS.app_version, lifespan=lifespan)

    if SETTINGS.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=SETTINGS.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def _auth_middleware(request: Request, call_next):
        path = request.url.path
        is_public = (
            request.method == "OPTIONS"
            or not path.startswith("/api")
            or path.startswith(PUBLIC_PREFIXES)
            or (request.method == "GET" and path in PUBLIC_GET_API)
        )
        if is_public:
            return await call_next(request)
        session = auth_service.session_from_request(request)
        if session is None:
            return JSONResponse({"detail": "Требуется авторизация"}, status_code=401)
        request.state.auth = session
        return await call_next(request)

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(specs.router, prefix="/api")
    app.include_router(stats.router, prefix="/api")
    app.include_router(tchx.router, prefix="/api")
    app.include_router(archive.router, prefix="/api")
    app.include_router(protocols.router, prefix="/api")
    app.include_router(pairs.router, prefix="/api")
    app.include_router(measure.router, prefix="/api")
    app.include_router(assistant.router, prefix="/api")
    app.include_router(docs.router, prefix="/api")

    # Собранный фронтенд (vite build → frontend/dist) отдаётся тем же процессом
    dist_dir = BASE_DIR.parent / "frontend" / "dist"
    if dist_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    return app


app = create_app()
