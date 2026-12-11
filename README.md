# DashBoard-WEB

Веб-аналог инженерного комплекса **MORION RESONATORS** ([DashBoard_New](https://github.com/ShadoVolf/DashBoard_New), ветка `Main_current_work`)
с веб-интерфейсом в архитектуре [RoketBot](https://github.com/ShadoVolf/RoketBot) и дизайном [dasboard_ts](https://github.com/ShadoVolf/dasboard_ts).

План разработки: [PLAN.md](PLAN.md) (9 этапов, 24 issues, вехи M1–M5).

## Архитектура

```
frontend/   React 19 + TypeScript + Vite + Tailwind 4      (дизайн — dasboard_ts)
    │  REST /api/* + сессия в HttpOnly cookie
backend/    Python 3.12 + FastAPI + SQLAlchemy 2.0 + Alembic (паттерн — RoketBot webapp.py)
    │       сервисы: auth · specs · stats · graph · archive · protocols · pairs · measure · assistant
    │  PyMySQL ──────────┐
mysql:8  ◄──────────────┘   (+ автоматический SQLite-фолбэк, как в RoketBot)
```

## Роли исходных репозиториев

| Репозиторий | Роль | Что берём |
|---|---|---|
| [DashBoard_New](https://github.com/ShadoVolf/DashBoard_New) | Функциональный эталон | Бизнес-логика и модель данных MySQL (спецификации, ТЧХ, архив, протоколы, пары) |
| [RoketBot](https://github.com/ShadoVolf/RoketBot) | Архитектура веб-слоя | FastAPI + сессии/cookie, auth-сервис с фолбэком `WEB_UI_PASSWORD`, SQLite-фолбэк, `spec_resolver.py` |
| [dasboard_ts](https://github.com/ShadoVolf/dasboard_ts) | Дизайн и UI-прототип | Компоненты, дизайн-токены, `mockDatabase.ts` как dev-сиды |

## Структура

```
backend/
  app/main.py           FastAPI-приложение: /api/health, CORS, auth-middleware, раздача frontend/dist
  app/config.py         Настройки из .env (приоритет: environ > .env > дефолт)
  app/db.py             SQLAlchemy-движок: MySQL → SQLite-фолбэк, ленивое подключение, retry 60 c
  app/models/           ORM-модели (users, specification, spec_log/trash, psidata, protocols, pairs, ...)
  app/schemas/          Pydantic-схемы API
  app/services/         auth_service, spec_service, spec_resolver (порт RoketBot), seeds
  app/routers/          REST-эндпоинты (/api/auth, /api/specs, ...)
  alembic/              миграции
  tests/                pytest (sqlite, сиды)
frontend/
  src/components/       LoginModal, TopMenuBar, AssistantDrawer, ConsoleDrawer, ChartSvg
  src/modules/          8 модулей-вкладок (StatDashboard, SpecEditorView, ...)
  src/api/              REST-клиент (fetch + cookie-сессия)
  src/types/            morion.ts — доменные типы
.github/workflows/      CI: ruff, pytest, tsc, vite build
```

## Запуск в разработке

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env                 # при необходимости отредактируйте
uvicorn app.main:app --reload --port 8000
```

Без MySQL автоматически поднимается SQLite-фолбэк `backend/data/dashboard_web.db`
(миграции Alembic применяются на старте, пустая БД наполняется dev-сидами: 3 пользователя,
5 спецификаций, температурные профили, справочники). Пароли dev-пользователей: `123`.

### Frontend

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000, проксирование /api → backend
```

Vite в dev-режиме проксирует `/api` на `http://localhost:8000` (см. `vite.config.ts`).

### Тесты и проверки

```bash
cd backend && ruff check . && pytest -q
cd frontend && npm run lint && npm run build
```

## Вход в систему

- **Логин + пароль** — проверка по таблице `users`: bcrypt (веб-пользователи),
  совместимость с DashBoard_New (plaintext, MD5/SHA-1/SHA-256 hex).
- **Штрихкод** — точное совпадение `BarCodeData` (как `is_barCode_exist` в DashBoard_New).
- **Фолбэк** — при недоступной БД вход по `WEB_UI_PASSWORD` из `.env` (пользователь `admin`).
- Сессия: токен `secrets.token_urlsafe(32)` в HttpOnly cookie `dw_session`,
  TTL `WEB_UI_SESSION_HOURS` (по умолчанию 12 ч), лимит 8 попыток входа в минуту с IP.
