# Журнал прогресу

Claude Code дописує сюди запис після кожної задачі (новий запис — угорі). Формат:

```
## YYYY-MM-DD · T## · назва задачі
- Зроблено: …
- Рішення: … (чому так, якщо не очевидно зі SPEC)
- Відомі проблеми / борг: …
- Наступна: T## [model]
```

Поточний стан: **модуль 1 · `feat/foundation`. Наступна задача: T04 [sonnet].**

---

## 2026-12-09 · T03 · моделі БД і перша міграція
- Зроблено: SQLAlchemy 2.1 + psycopg 3 + Alembic; `app/db.py` (engine, `SessionLocal`, `get_db`); моделі 19 таблиць у `app/models/` (9 PG-enum, CHECK, UNIQUE, індекси, `grid_cell` як STORED generated, EXCLUDE на `gear_bookings`); міграція `9b355d5b077d` з `citext`, `btree_gist`, сідами `satellite_groups` (stations, visual) і `model_settings` (k_h, k_m, k_l, t_ref_hours); тести схеми на окремій БД `nadnebo_test`.
- Рішення: naming convention для обмежень; `citext` для email; CHECK «період обмежений і непорожній» на бронюваннях; `alembic` позначено як third-party для ruff (тека `alembic/` плутала isort); у `env.py` URL береться з налаштувань, тести передають свій через `config.attributes`.
- Відомі проблеми / борг: ключ `grid_cell` для гостя (T12) у Python має давати той самий рядок, що й SQL (`numeric` округлює половину від нуля, а `round()` у Python — до парного): використовувати `Decimal.quantize(ROUND_HALF_UP)`. Після зміни залежностей потрібен `make up` (перезбирає образ).
- Наступна: T04 [sonnet]

## 2026-12-09 · T02 · каркас фронтенду
- Зроблено: `frontend/` (Vite 8 + React 19 + TS, React Router 8, TanStack Query, ESLint flat config), `tokens.css` (Графіт + нічні токени) і `base.css`, шрифти IBM Plex через `@fontsource`, оболонка `AppShell` (шапка з навігацією і годинником EET/UTC через `Intl`, футер з атрибуціями), маршрути-заглушки, проксі `/api` → `localhost:8000`.
- Рішення: шрифти локально з `@fontsource`, а не з Google Fonts (працює офлайн, без зовнішніх запитів); один `tsconfig.json` замість project references (простіше `tsc --noEmit`).
- Відомі проблеми / борг: перемикач нічного режиму в шапці — у T34; у шапці поки текст «Локацію не вибрано» — підключиться після T05/T18.
- Наступна: T03 [opus]

## 2026-12-09 · T01 · каркас бекенду
- Зроблено: `backend/` (FastAPI, `GET /api/v1/health`, pydantic-settings з `.env`, ruff, pytest, uv.lock), `Dockerfile` (python:3.12-slim + uv), `docker-compose.yml` (db postgres:16 з томом і healthcheck, backend `--workers 1` з монтуванням `./backend`).
- Рішення: venv у `/opt/venv`, щоб монтування коду не перекривало залежності; порт БД назовні не публікується (5432 на Mac зайнятий, бекенду не потрібен).
- Відомі проблеми / борг: `make check` поки падає на `fe-check` — фронтенду ще немає (T02). Попередження Starlette про `httpx` у TestClient — нешкідливе.
- Наступна: T02 [sonnet]

## 2026-12-09 · T00 · стартові документи
- Зроблено: SPEC, DESIGN, PLAN, CLAUDE.md, правила, скіл `/next-task`, Makefile, Stop-хук — закомічено в `main` автором.
- Рішення: варіант Lite; PostgreSQL у Docker (без Supabase/Neon); бекенд один процес; фронтенд у розробці запускається на Mac поза Docker; деплой опційний.
- Відомі проблеми: macOS 12 офіційно не підтримується Claude Code і новими Docker Desktop — не оновлювати Docker Desktop і VS Code до здачі.
- Наступна: T01 [sonnet]
