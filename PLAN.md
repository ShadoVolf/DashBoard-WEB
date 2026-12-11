# DashBoard-WEB — план разработки

> Веб-аналог инженерного комплекса **MORION RESONATORS** ([DashBoard_New](https://github.com/ShadoVolf/DashBoard_New), ветка `Main_current_work`) с веб-интерфейсом в архитектуре [RoketBot](https://github.com/ShadoVolf/RoketBot) и дизайном [dasboard_ts](https://github.com/ShadoVolf/dasboard_ts).

Версия плана: 1.0 · Дата: 2026-12-11
Каждая задача привязана к GitHub Issue в этом репозитории. Статус выполнения отмечается **в этом файле** (разделы 4 и 9).

---

## 1. Роли исходных репозиториев

| Репозиторий | Технологии | Роль в проекте | Что берём |
|---|---|---|---|
| [DashBoard_New](https://github.com/ShadoVolf/DashBoard_New) | Python, DearPyGui, MySQL | **Функциональный эталон** | Бизнес-логику и алгоритмы: статистика (Statistik), ТЧХ (ResonatorGraph), архив (Archive_View), спецификации (SpecEditor), протоколы (Protocol_Manager, PSI_Specification), пары (Resonator_Pairs), измерения (FrequencyMeasure, RT, Virtual_Measure, Temperature_Measure), ассистент (Assistant); модель данных MySQL |
| [RoketBot](https://github.com/ShadoVolf/RoketBot) | Python, FastAPI, SQLAlchemy | **Архитектура веб-слоя** | Паттерн `webapp.py` (REST API + WebSocket + сессии/middleware), `auth_service.py` (вход по БД + фолбэк по паролю из .env), SQLite-фолбэк при недоступном MySQL, `llm_client.py`/`ai_parser.py`/`chat_parser.py`, `protocol_service.py`+`pdf_render.py` (reportlab/QR), Dockerfile, компоновка сервисного слоя |
| [dasboard_ts](https://github.com/ShadoVolf/dasboard_ts) | React 19, TypeScript, Vite, Tailwind 4 | **Дизайн и UI-прототип** | Все компоненты (LoginModal, TopMenuBar, AssistantDrawer, ConsoleDrawer, ChartSvg) и модули (StatDashboard, ResonatorGraphView, ArchiveView, SpecEditorView, ProtocolManagerView, ResonatorPairsView, MeasurementsView, DocumentationView); `mathEngine.ts` — референс для проверки портированных алгоритмов; `mockDatabase.ts` — dev-сиды |
| **DashBoard-WEB** (этот репозиторий) | — | **Целевой продукт** | — |

## 2. Целевая архитектура и стек

```
frontend/   React 19 + TypeScript + Vite + Tailwind 4      (дизайн — dasboard_ts)
    │  REST /api/* + WebSocket (диалог ассистента), сессия в cookie
backend/    Python 3.12 + FastAPI + SQLAlchemy 2.0 + Alembic (паттерн — RoketBot webapp.py)
    │       сервисы: auth · specs · stats · graph · archive · protocols · pairs · measure · assistant · docs
    │  PyMySQL ──────────┐
mysql:8  ◄──────────────┘   (+ автоматический SQLite-фолбэк, как в RoketBot)
LLM (OpenAI-совместимый API / LM Studio) — nl_query ассистента (порт llm_client.py)
docker-compose: backend + mysql:8 + nginx(frontend)   ·   CI: GitHub Actions (ruff, pytest, tsc, vite build)
```

Структура каталогов:

```
backend/            FastAPI-приложение
  app/main.py       app/config.py   app/db.py
  app/models/       ORM-модели (issue #4)
  app/services/     бизнес-логика (порты из DashBoard_New)
  app/routers/      REST-эндпоинты
  tests/
frontend/           React-приложение (каркас из dasboard_ts)
  src/components/   LoginModal, TopMenuBar, AssistantDrawer, ConsoleDrawer, ChartSvg
  src/modules/      8 модулей-вкладок
  src/types/        src/utils/    src/api/
docs/               документация
docker/             Dockerfile, nginx.conf, docker-compose.yml
.github/workflows/  CI
```

## 3. Легенда отметок о выполнении

| Отметка | Значение |
|---|---|
| ⬜ | Не начато |
| 🚧 | В работе (ветка `feature/issue-N-*`, PR открыт) |
| ✅ | Выполнено (issue закрыт, изменения в `main`) |
| ⏸ | Отложено |

Правило: issue закрыт → его строка в таблице этапа (раздел 4) переводится в ✅, и в журнал (раздел 9) добавляется запись с датой и кратким итогом.

## 4. Этапы и задачи (Issues)

### Этап 0 — Инфраструктура

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#1](https://github.com/ShadoVolf/DashBoard-WEB/issues/1) | Каркас репозитория: структура, README, CI | ✅ | — |
| [#2](https://github.com/ShadoVolf/DashBoard-WEB/issues/2) | Backend-каркас: FastAPI + SQLAlchemy + SQLite-фолбэк | ✅ | #1 |
| [#3](https://github.com/ShadoVolf/DashBoard-WEB/issues/3) | Frontend-каркас: Vite + React 19 + TS + Tailwind 4 | ✅ | #1 |

Шаги: 0.1 — структура каталогов, README со ссылками на источники, .gitignore, .env.example, CI-пайплайн (#1); 0.2 — FastAPI-приложение с `/api/health`, config.py из .env, SQLAlchemy-движок с фолбэком MySQL→SQLite по образцу RoketBot (#2); 0.3 — перенос сборочного каркаса и дизайн-токенов dasboard_ts, типы `morion.ts`, App-shell с мульти-вкладками (#3).
**Результат этапа:** «зелёный» CI, обе половины приложения поднимаются и стыкуются по `/api/health`.

### Этап 1 — Ядро: данные, авторизация, оболочка

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#4](https://github.com/ShadoVolf/DashBoard-WEB/issues/4) | Схема БД и ORM-модели + сиды | ✅ | #2 |
| [#5](https://github.com/ShadoVolf/DashBoard-WEB/issues/5) | Сервис авторизации и сессии | ✅ | #4 |
| [#6](https://github.com/ShadoVolf/DashBoard-WEB/issues/6) | UI входа и оболочка приложения (LoginModal, TopMenuBar) | ✅ | #3, #5 |

Шаги: 1.1 — ORM-модели всех таблиц (users, specification+нормы, spec_log, измерения, temperatureprofile/profiledata, protocols, pairs, documentation) с Alembic и сидами; поля сверяются с реальными таблицами DashBoard_New (#4); 1.2 — auth-сервис: вход по логину/паролю (bcrypt) и по штрихкоду, сессионные cookie, фолбэк `WEB_UI_PASSWORD` по образцу RoketBot (#5); 1.3 — дизайн-перенос LoginModal и TopMenuBar из dasboard_ts, контейнеры AssistantDrawer/ConsoleDrawer (#6).
**Результат этапа (веха M1):** пользователь входит в систему и видит оболочку приложения с меню модулей.

### Этап 2 — Спецификации

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#7](https://github.com/ShadoVolf/DashBoard-WEB/issues/7) | Сервис спецификаций (backend) | ✅ | #4 |
| [#8](https://github.com/ShadoVolf/DashBoard-WEB/issues/8) | SpecEditorView (frontend) | ✅ | #6, #7 |

Шаги: 2.1 — CRUD + клонирование + корзина (мягкое удаление/восстановление) + журнал `spec_log` + нормализация названий (порт `spec_resolver.py` из RoketBot) (#7); 2.2 — таблица и карточка редактирования со всеми нормами Fr/Fs/FL/R/C0/C1/L1/Q, журнал в UI (#8).
**Результат этапа:** полный жизненный цикл спецификации через UI, как в DashBoard_New/SpecEditor.

### Этап 3 — Статистика и мат-движок ТЧХ

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#9](https://github.com/ShadoVolf/DashBoard-WEB/issues/9) | Сервис статистики (backend) | ✅ | #4 |
| [#10](https://github.com/ShadoVolf/DashBoard-WEB/issues/10) | StatDashboard (frontend) | ✅ | #6, #9 |
| [#11](https://github.com/ShadoVolf/DashBoard-WEB/issues/11) | Мат-движок ТЧХ: аппроксимация, скачки, экстремумы (backend) | ✅ | #4 |

Шаги: 3.1 — порт Statistik: N, мин/макс, среднее, медиана, СКО, выход годных, брак по нормам, выбросы 1.5×IQR, KDE по Сильверману, групповые сводки, CSV (#9); 3.2 — перенос StatDashboard: фильтры номенклатуры/партий/слотов, карточки метрик, кривые плотности с границами норм (#10); 3.3 — вынесенный мат-движок: МНК-полином 2–5, монотонность, Jump+/Jump−, Tmax/Tmin по всем параметрам ТЧХ; проверка на `debug_data_before_mask.csv` (50 резонаторов) против mathEngine.ts (#11).
**Результат этапа (веха M2):** главные расчётные сценарии работают на реальных данных; числа сверены с DashBoard_New.

### Этап 4 — Графики резонаторов

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#12](https://github.com/ShadoVolf/DashBoard-WEB/issues/12) | ResonatorGraphView + ChartSvg (frontend) | ✅ | #6, #11 |

Шаги: отрисовка ТЧХ и аппроксимации на SVG, отметки скачков и экстремумов, таблица метрик, выбор степени полинома.
**Результат этапа:** графики совпадают с dasboard_ts на том же наборе данных.

### Этап 5 — Архив БД

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#13](https://github.com/ShadoVolf/DashBoard-WEB/issues/13) | Сервис архива (backend) | ✅ | #4 |
| [#14](https://github.com/ShadoVolf/DashBoard-WEB/issues/14) | ArchiveView (frontend) | ✅ | #6, #13 |

Шаги: 5.1 — каскадный фильтр Источник → Тип → Спецификация → МСК → Дата, поиск по номерам, температурные таблицы, экспорт CSV, журнал действий (#13); 5.2 — каскадные фильтры с ленивой загрузкой, таблица с пагинацией, модальное окно темп. таблицы (#14).
**Результат этапа:** сценарий «фильтр → поиск → просмотр → экспорт» на реальных данных.

### Этап 6 — Протоколы и пары

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#15](https://github.com/ShadoVolf/DashBoard-WEB/issues/15) | Сервис протоколов и PDF (backend) | ✅ | #7 |
| [#16](https://github.com/ShadoVolf/DashBoard-WEB/issues/16) | ProtocolManagerView (frontend) | ✅ | #6, #15 |
| [#17](https://github.com/ShadoVolf/DashBoard-WEB/issues/17) | Сервис подбора пар резонаторов (backend) | ✅ | #9 |
| [#18](https://github.com/ShadoVolf/DashBoard-WEB/issues/18) | ResonatorPairsView (frontend) | ✅ | #6, #17 |

Шаги: 6.1 — формирование протокола/паспорта ПСИ по МСК и диапазону номеров, PDF (reportlab + matplotlib + QR по образцу RoketBot/pdf_render.py), архив протоколов (#15); 6.2 — печатная форма в браузере (`@media print`) и архив протоколов в UI (#16); 6.3 — матричный алгоритм подбора пар по F1−F2 (целевая ΔF) и |R1−R2|, режимы min_diff/max_count (#17); 6.4 — настройка подбора и таблица пар (#18).
**Результат этапа (веха M3):** протокол с QR и графиком скачивается как PDF; пары формируются из реальных измерений.

### Этап 7 — Измерения

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#19](https://github.com/ShadoVolf/DashBoard-WEB/issues/19) | Сервисы измерений: Ч3-85/6, РТ-стенд, виртуальный замер, профили (backend) | ✅ | #4 |
| [#20](https://github.com/ShadoVolf/DashBoard-WEB/issues/20) | MeasurementsView (frontend) | ✅ | #6, #19 |

Шаги: 7.1 — расчётный движок Ч3-85/6 (to_ppm, невязки, монотонность, выбросы), стенд РТ (iMax/iUst/uUst1/dfTime1Ppm), виртуальный замер, температурные профили и коррекция выбросов (#19); 7.2 — четыре вкладки измерений в UI (#20).

### Этап 8 — Ассистент, консоль, документация

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#21](https://github.com/ShadoVolf/DashBoard-WEB/issues/21) | Ассистент: команды + LLM, консоль операций | ✅ | #5, #9, #15 |
| [#22](https://github.com/ShadoVolf/DashBoard-WEB/issues/22) | Документация в приложении (DocumentationView) | ✅ | #4, #6 |

Шаги: 8.1 — детерминированный командный маршрутизатор (порт chat_parser.py) + nl_query через LLM (порт ai_parser.py/llm_client.py), WebSocket-диалог, AssistantDrawer и ConsoleDrawer с журналом операций (#21); 8.2 — статьи из таблиц `documentation`/`documentation_image`: дерево разделов, поиск, картинки (#22).
**Результат этапа (веха M4):** ассистент отвечает точными командами без LLM и свободными формулировками через LLM; справка доступна из приложения.

### Этап 9 — Релиз

| Issue | Задача | Статус | Зависит от |
|---|---|---|---|
| [#23](https://github.com/ShadoVolf/DashBoard-WEB/issues/23) | Docker Compose и деплой | ⬜ | #6 |
| [#24](https://github.com/ShadoVolf/DashBoard-WEB/issues/24) | Приёмка v0.1.0 и релиз | ⬜ | все выше |

Шаги: 9.1 — docker-compose (backend + mysql:8 + nginx), .env.example, README запуска (#23); 9.2 — E2E-сценарии всех модулей, сверка чисел с DashBoard_New на общем наборе данных, тег `v0.1.0`, Release Notes (#24).
**Результат этапа (веха M5):** `docker compose up` поднимает систему с нуля; релиз v0.1.0 опубликован.

## 5. Граф зависимостей

```
#1 → #2 → #4 → #5 ─┐
      │             ├→ #6 ─┬→ #8   → (M1)
      └→ #3 ────────┘      ├→ #10, #12, #14, #16, #18, #20
   #4 → #7 ─────→ #8, #15  ├→ #21 (ассистент)
   #4 → #9 ─────→ #10, #17, #21
   #4 → #11 ────→ #12
   #4 → #13 ────→ #14
   #4 → #19 ────→ #20
   #4 → #22
   #7 → #15 ────→ #16, #21
   все ─────────→ #23 → #24
```

Параллельные треки: после M1 backend-задачи (#9, #11, #13, #19) и frontend-задачи ведутся параллельно; внутри этапа 6 цепочка #15→#16 и #17→#18 независимы друг от друга.

## 6. Вехи

| Веха | Содержит | Признак готовности |
|---|---|---|
| M1 — Ядро | #1–#6 | Вход по паролю/штрихкоду, оболочка с меню модулей |
| M2 — Расчёты | #7–#12 | Спецификации редактируются; статистика и ТЧХ сверены с DashBoard_New |
| M3 — Архив, протоколы, пары | #13–#18 | Архив ищет и экспортирует; PDF-протокол с QR; пары строятся |
| M4 — Измерения и ассистент | #19–#22 | Четыре расчётных сценария; ассистент с LLM; справка |
| M5 — Релиз | #23–#24 | `docker compose up` с нуля; тег v0.1.0 |

## 7. Риски и их снятие

| Риск | Снятие |
|---|---|
| Расхождение портированных алгоритмов с DashBoard_New | Каждая расчётная задача (#9, #11, #17, #19) проверяется pytest'ом против эталонных чисел и/или mathEngine.ts на общем тестовом наборе |
| Нет доступа к боевому MySQL во время разработки | SQLite-фолбэк (паттерн RoketBot) + dev-сиды из mockDatabase.ts; MySQL только в compose и на приёмке |
| Дизайн «уплывает» от dasboard_ts | Переносим index.css-токены и компоненты напрямую, не переписывая; сверка по скриншотам в PR |
| LLM-зависимость ассистента | Точные команды работают полностью без LLM; LLM — только фолбэк nl_query, модель и endpoint настраиваются в .env |
| Шрифты и PDF на сервере | Шрифты берём из репозиториев (fonts/ в DashBoard_New и RoketBot), упаковать в образ backend'а |

## 8. Как работать с планом (workflow)

1. Взять issue из готового к работе этапа (зависимости закрыты).
2. Перевести его строку в разделе 4 в 🚧, завести ветку `feature/issue-N-кратко`.
3. PR с описанием и фразой `closes #N` — после merge issue закроется автоматически.
4. Закрытый issue → ✅ в разделе 4 + запись в журнале (раздел 9) с датой.
5. Веху считать достигнутой, когда все её issues ✅.

## 9. Отметки о выполнении (журнал)

| Дата | Issue | Что сделано | Статус |
|---|---|---|---|
| 2026-12-11 | — | Проанализированы 4 репозитория-источника (структура, стек, README, схема БД, прототипы); определена архитектура | ✅ |
| 2026-12-11 | #1–#24 | Созданы 16 labels (10 фаз + 6 областей) и 24 issues с чек-листами, критериями приёмки и зависимостями | ✅ |
| 2026-12-11 | — | Составлен и закоммичен этот план (PLAN.md) | ✅ |
| 2026-12-11 | #1 | Каркас репозитория: backend/frontend, README со ссылками на источники, .gitignore, .env.example, CI (ruff, pytest, tsc, vite build) | ✅ |
| 2026-12-11 | #2 | Backend-каркас: FastAPI + SQLAlchemy 2.0, config.py из .env (приоритет environ > .env), /api/health, движок MySQL→SQLite-фолбэк (ленивое подключение, retry 60 c, pool_pre_ping — порт RoketBot db.py), auth-middleware с белым списком публичных путей (паттерн webapp.py) | ✅ |
| 2026-12-11 | #3 | Frontend-каркас: Vite + React 19 + TS + Tailwind 4 перенесён из dasboard_ts, дизайн-токены index.css, типы morion.ts, App-shell с мульти-вкладками, прокси /api → backend | ✅ |
| 2026-12-11 | #4 | ORM-модели всех таблиц: users (порт `пользователи`), specification + нормы Fr/Fs/FL/R/C0/C1/L1/Q/Mono/RcRb, specification_log/trash, spc_map_table, psi_measure_id, psidata, psidatatemp, psi_measure_protokol_id, resonator_pairs_pool/pairs/log, documentation(+_image), temperatureprofile/profiledata, справочники (resonatortype, korpus, tu); Alembic-миграция; сиды из mockDatabase.ts (4 пользователя bcrypt, 5 спецификаций, 4 профиля, справочники, spc_map) | ✅ |
| 2026-12-11 | #5 | Auth-сервис: вход по логину/паролю (bcrypt + совместимость DashBoard_New: plaintext/MD5/SHA-1/SHA-256 hex), вход по штрихкоду (BarCodeData), cookie-сессии dw_session (HttpOnly, SameSite=Lax, TTL WEB_UI_SESSION_HOURS=12 ч), фолбэк WEB_UI_PASSWORD, лимит 8 попыток/мин/IP; 25 pytest зелёные | ✅ |
| 2026-12-11 | #6 | LoginModal (вход по паролю/штрихкоду через /api/auth, комбобокс из /api/auth/users) и TopMenuBar из dasboard_ts; контейнеры AssistantDrawer/ConsoleDrawer; восстановление сессии через /api/auth/me; оболочка с меню модулей | ✅ |
| 2026-12-11 | #7 | Сервис спецификаций: CRUD, клонирование (create_spec с base_from), корзина — снимок JSON в specification_trash + флаг Deleted, восстановление, журнал specification_log с diff "{col}: {old} -> {new}", нормализация названий (порт RoketBot/spec_resolver.py: транслитерация Р↔P/К↔K/М↔M, запятая/точка/дефис эквивалентны) в поиске и GET по имени | ✅ |
| 2026-12-11 | #8 | SpecEditorView: таблица спецификаций с поиском, карточка редактирования (Основное / Допуска и нормы Fr/Fs/FL/R/C0/C1/L1/Q+Mono/RcRb / Параметры ТЧХ / Опции вывода), вкладка журнала из /api/spec-log, корзина и восстановление через UI; CRUD через /api/specs (create/update/clone/trash/restore по ID); веха M1 достигнута (#1–#6 ✅) | ✅ |
| 2026-12-11 | #11 | Мат-движок ТЧХ: полный порт mathEngine.ts → math_engine.py — МНК-полином 2–5 (нормальные уравнения + Гаусс с частичным выбором, центрирование x), монотонность (max-отклонение от полинома на [A,B], исключение краёв), Jump+/Jump− (перпендикулярное расстояние (y−P(x))/√(1+P′(x)²)), экстремумы Tmax/Tmin с шагом 0.05/0.25, KDE по Сильверману, статистика слота 1.5×IQR; эталон сгенерирован оригинальным mathEngine.ts через node (backend/tools/gen_tchx_reference.mjs) на debug_data_before_mask.csv — 43 кейса pytest сошлись с rel_tol 1e-9 | ✅ |
| 2026-12-11 | #9 | Сервис статистики: POST /api/stats/describe (N, мин/макс, среднее, медиана, СКО, брак по нормам, выбросы 1.5×IQR, выход годных), POST /api/stats/summary (групповые сводки по слотам/МСК + KDE-кривые 160 точек + нормы спецификации), GET /api/stats/export.csv (BOM + «;»), GET /api/measurements/batches (партии МСК с датой/количеством/слотами); сиды измерений — 226 синтетических (порт buildSeededMeasurements) + 48 реальных из debug_data_before_mask.csv (порт loadDebugCsvResonators, партии «CSV-debug-mask»); Psidata + Fs_Ppm/FL_Ppm (миграция f7d406050471) | ✅ |
| 2026-12-11 | #10 | StatDashboard: фильтры номенклатуры (тип/номинал/поиск/спецификация), выбор партий МСК (поиск, «последние N», добавленные), слоты измерений, параметр анализа Fr/Fs/FL/R/C0/C1/L1/Q, очистка 1.5×IQR и режим «без ёмкости»; кривые плотности KDE с границами норм на ChartSvg, таблица результатов, экспорт CSV с сервера; расчёт полностью на backend (/api/stats/summary), сводка по CSV-партии совпала с эталоном mathEngine.ts (44 после очистки, 100% годных) | ✅ |
| 2026-12-11 | #12 | ResonatorGraphView + ChartSvg: ТЧХ и аппроксимация на SVG (до 6 резонаторов), отметки границ [A,B], выбор параметра кривой (F/FL/R/Q/C0/Cq/L/Rb), степени полинома 2–5 и интервала; метрики МНК — таблица Монотонность/T(Mono)/Jump(±)/T(±)/Tmax/Tmin; кривые из psidatatemp, расчёт на backend (/api/tchx/resonators, /api/tchx/curves, /api/tchx/analyze); реальные данные партии CSV-debug-mask; веха M2 достигнута (#7–#12 ✅) | ✅ |
| 2026-12-11 | #13 | Сервис архива: каскад Источник→Тип(NameR)→Спецификация→МСК→Дата→Файл (/api/archive/cascade, ленивые distinct-уровни), поиск с пагинацией (/api/archive/search: приоритет номеров над каскадом, диапазоны JN4450-4460 / 26-6130-001-26-6130-010 / ET-001-ET-003 с фолбэком подстроки), темп-таблицы psidatatemp (/api/archive/temp-table), экспорт CSV 17 колонок BOM+«;» (/api/archive/export.csv), статус Годен/Брак пересчитывается по нормам спецификации на лету (порт build_archive_status_df), журнал psidata_actions_log + удаление с JSON-снимком и восстановлением psidata_deleted_resonators_log (/api/archive/delete|restore|actions-log|deleted-log); 11 pytest | ✅ |
| 2026-12-11 | #14 | ArchiveView: каскадные фильтры с ленивой загрузкой опций с сервера и сбросом «хвоста» при смене уровня, поиск по номерам с дебаунсом, таблица с серверной пагинацией (50/стр, назад/вперёд, total/pages), модальное окно темп-таблицы из /api/archive/temp-table, экспорт CSV ссылкой (cookie-сессия), удаление выбранных и «Восстановить» из журнала удалений; нормативная строка активной спецификации из /api/specs | ✅ |
| 2026-12-11 | #15 | Сервис протоколов и PDF: /api/protocols/create по МСК+диапазону номеров (порт Protocol_Print.print_custom_protocol) — фильтр годных по нормам, естественная сортировка _nat_sort_key, ProtokolN=MAX+1, заголовок в psi_measure_protokol_id + снапшот строк в psi_protokol_archive (новая модель+миграция c5d8e2a91b47); PDF (pdf_render — порт RoketBot/pdf_render.py): A4 portrait 10/10/10/15 мм, DejaVu из backend/fonts, шапка-реквизиты + QR-код (qrcode, 16 мм) замера, таблица заголовок+Макс/Мин+6 строк статистики+данные с подсветкой брака #FFFACD/#FF9933, график ТЧХ F(T) через matplotlib (Agg), футер «Страница N/Исполнитель»; архив /api/protocols (реквизиты + Current_Count), повторная выгрузка /api/protocols/{id}/pdf из снапшота с QR=ID протокола и графиком; 8 pytest (PDF стартует с %PDF, содержит таблицы/QR/график) | ✅ |
| 2026-12-11 | #16 | ProtocolManagerView: форма создания (спецификация → МСК из /api/archive/cascade, номера-строка, тип ПСИ/ОТК/Паспорт, заказчик, лот, примечание; сводка Всего/Годных/Брак заранее через /api/archive/search), архив протоколов из /api/protocols с реквизитами, печатная форма в браузере (.print-only-area + @media print, window.print()) из /api/protocols/{id}: шапка с QR=№, нормы, полная таблица результатов с округлением по roundMap, скачивание PDF ссылкой /api/protocols/{id}/pdf; сценарий «сформировать → посмотреть → скачать PDF» проходит end-to-end | ✅ |
| 2026-12-11 | #17 | Сервис подбора пар: form_pairs — точный порт mathEngine.ts formPairs (матрица |s1|×|s2|, |(F1−F2)−targetΔF|≤maxPpm и |R1−R2|≤maxOhm, score=(absDev/maxPpm+dr/maxOhm)/nMetrics, режимы min_diff/max_count, жадный разбор, счётчики NaN/отсева и тексты ошибок 1:1); эталон сгенерирован оригинальным mathEngine.ts через node (backend/tools/gen_pairs_reference.mjs) — 8 кейсов pytest сошлись rel_tol 1e-9; пул resonator_pairs_pool: добавление замера идемпотентно по measure_id или по МСК (/api/pairs/pool/add|clear|remove|reset-used), сохранение пар → resonator_pairs + пул used + журнал resonator_pairs_log (/api/pairs/form|save|saved|log); f1/f2/r1/r2 NaN→null (JSON как JSON.stringify в JS-эталоне) | ✅ |
| 2026-12-11 | #18 | ResonatorPairsView: настройки подбора (параметры F/R, целевая ΔF, допуски, maxPairs, алгоритм min_diff/max_count) с дефолтами UI-прототипа, пул из БД: добавление замера по ID или партии по МСК, таблица пула с удалением и счётчиками free/used, подбор на backend (/api/pairs/form), статистика прогона (кандидаты/отсев/отобрано), «Зафиксировать» → /api/pairs/save (пул → used), сброс пула (reset-used+clear), таблица пар с F/R обеих сторон и ΔF/ΔR, экспорт CSV (12 колонок, BOM+«;»); подбор выполняется на реальных измерениях из БД; веха M3 достигнута (#13–#18 ✅) | ✅ |
| 2026-12-11 | #19 | Сервисы измерений: расчётный движок Ч3-85/6 — порт FrequencyMeasure/calculations.py через mathEngine.ts (to_ppm, локальные невязки скользящим полиномом, монотонность, выбросы, calc_ppm_relative), эталон сгенерирован оригинальным mathEngine.ts через node (gen_measure_reference.mjs, серии: выбег −45 ppm + глитч, синусоида, CSV 48 строк) — 19 pytest rel_tol 1e-9; условия приёмки из config.py (±100 ppm, Mono ≤ 50 ppm, порог выброса); стенд РТ — параметры Imax/Iust/Uust_1/DF_Time_1 из спецификации + симуляция переходных кривых ΔF(t)/I(t)/U(t) с временем установления; виртуальный замер — порт Virtual_Data.generate_value/_delta_max (uniform-отклонение, brute-force max_attempts=64 с сохранением статуса годности, отсечка 0-маркера), запись в psidata Virtual_Data=1 + PsiMeasureId + клонирование кривых psidatatemp, МСК уникален; температурные профили (temperatureprofile/profiledata) и коррекция выбросов — порт TempOutlier_Correction (MAD-порог 3·1.4826·MAD, маркер 100000, regression_replace полиномом — для F 3-й степени, smooth_curve_poly); сессии электроизмерений KH7700/TCH2200/Saunders 250B; API /api/measure/freq/analyze\|simulate\|config, rt/params\|run, virtual/settings\|create, temp/profiles\|correct, elec/sessions | ✅ |
| 2026-12-11 | #20 | MeasurementsView — пять вкладок на данных backend (клиентские mock-записи удалены из App.tsx): электроизмерения (сессии замеров с установками и годными); Ч3-85/6 — номинал/порог, симуляция опроса + расчёт на сервере: кривая ΔF ppm, карточки монотонности/выбросов, таблица невязок с подсветкой, блок приёмки (±100 ppm / Mono ≤ 50 / без выбросов); стенд РТ — выбор спецификации → параметры Imax/Iуст/Uуст1/ΔF(10 мин) + прогон: графики ΔF(t) и I(t)/U(t), время установления; виртуальный замер — настройки virtual_settings.json (вариация %/абс, preserve_status), генерация в БД, итоговая таблица; температурные таблицы — профили с сервера + коррекция выбросов (исходная/скорректированная кривая, медиана/σ/порог MAD, выбор параметра); api/measure.ts | ✅ |
| 2026-12-11 | #21 | Ассистент: детерминированный командный маршрутизатор — порт RoketBot/chat_parser.py (спецификации/интервалы/статистика/протоколы/ТЧХ; веб-адаптации: номера с дефисами «826-88-001» через archive-парсер, ID протоколов с автоинкремента от 1, хвост поиска через \s+); LLM-фолбэк — порт ai_parser.py + llm_client.py (OpenAI-совместимый API/LM Studio, httpx, настройки LLM_* в .env, детерминированные команды работают без LLM); обработчики на данных backend: статистика по МСК/номерам/замеру/спецификации/типу за период (нормы Min/Max + выбросы IQR 1.5×, секции по спецификации, combined/split), карточка норм спецификации, профили, протоколы (поиск/реквизиты/ссылка PDF), ТЧХ-замеры (Mono/Jump±/Fr/R); навигационные команды прототипа («открой статистику/графики/архив/…», «сводка по базе»); WebSocket-канал /api/assistant/ws (cookie-сессия, без авторизации close 1008 до accept — паттерн RoketBot webapp.py) + REST-дубль /ask; журнал операций ops-log с логинами пользователей (append_op на команды/переходы/ошибки); AssistantDrawer — WS с индикатором канала и REST-фолбэком, быстрые команды, автопереход по navigate и открытие PDF; ConsoleDrawer — серверный журнал (обновление 15 с) + локальные события с разделением секций, очистка обоих; 27 pytest | ✅ |
| 2026-12-11 | #22 | Документация: docs_service — дерево разделов со статьями, поиск по заголовку/разделу/тексту (casefold), статья по slug (слаги с «/» — dashboard/overview — через :path-роут) с картинками: маркеры [[img:PLACEHOLDER]] в контенте + documentation_image (BLOB + MimeType + Caption) → /api/docs/image/{id}; сиды — 6 статей (пять из DOC_ARTICLES dasboard_ts + «Ассистент и консоль») и картинка morion_40.png как BLOB с Placeholder=logo; DocumentationView на API: дерево по разделам, поиск с дебаунсом, рендер картинок в контенте статьи, подписи; 9 pytest; **веха M4 достигнута (#19–#22 ✅)** | ✅ |

## 10. Ссылки

- Функциональный эталон: https://github.com/ShadoVolf/DashBoard_New (ветка `Main_current_work`)
- Архитектура веб-слоя: https://github.com/ShadoVolf/RoketBot
- Дизайн/UI-прототип: https://github.com/ShadoVolf/dasboard_ts
- Issues: https://github.com/ShadoVolf/DashBoard-WEB/issues
