# Журнал прогресу

Claude Code дописує сюди запис після кожної задачі (новий запис — угорі). Формат:

```
## YYYY-MM-DD · T## · назва задачі
- Зроблено: …
- Рішення: … (чому так, якщо не очевидно зі SPEC)
- Відомі проблеми / борг: …
- Наступна: T## [model]
```

Поточний стан: **модуль 2 · `feat/orbital-data`. T07 виконано. Наступна: PR 2, далі T08 [opus].**

---

## 2026-12-09 · T07 · планувальник і API каталогу
- Зроблено: `app/scheduler.py` (APScheduler `BackgroundScheduler`, по одному interval-завданню на активну групу з `refresh_hours`, id `celestrak:<code>`), запуск у lifespan (`SCHEDULER_ENABLED`); `GET /satellites?group=&q=&page=` (по 50, пошук за назвою або NORAD), `GET /satellites/{norad}` (+ останні елементи), `GET /elements/current?group=` (останній OMM на супутник); `GET /admin/imports`, `POST /admin/imports/{source}/run` (`celestrak` або `celestrak:<code>`), лише admin. Тести: `tests/api/test_catalog.py`.
- Рішення: планувальник стартує до `sync_jobs` — лише запущений планувальник дотримується унікальності id (перевірено тестом); перший запуск через 30 с після старту, повтори відсікає правило 2 год в імпортері; ручний запуск іде тим самим кодом, тож 2 год діють і для нього (може бути `skipped`); `httpx` перенесено з dev у runtime; `uv.lock` перегенеровано uv 0.5 (як в образі), щоб не міняти формат файлу.
- Відомі проблеми / борг: після рестарту завдання перераховуються з нуля (jobstore у пам'яті) — це нормально завдяки правилу 2 год; зміна `refresh_hours`/`is_active` підхоплюється лише після рестарту (адмінка груп — T3x має викликати `sync_jobs`).
- Наступна: PR 2, далі T08 [opus]

## 2026-12-09 · T06 · імпортер CelesTrak
- Зроблено: `app/ingest/celestrak.py` (`parse_omm`, `import_group`, `import_all`) і CLI `app/ingest/run.py` (`make import`). Upsert `satellites`, новий рядок `orbital_elements` лише для нового epoch (`ON CONFLICT DO NOTHING`), членство в групі синхронізується з останньою відповіддю, кожен запуск пишеться в `import_runs` (`source = celestrak:<code>`). Реальний імпорт: stations 18, visual 156, усього 171 супутник.
- Рішення: правило 2 год рахується від останнього `ok` (помилка вікно не відкриває); не-200 і мережеві помилки — до 3 спроб із паузами 5 і 15 с; 200 з не-JSON тілом — помилка без повторів; один зіпсований запис відкочує весь імпорт групи; `records_upserted` = кількість нових epoch.
- Відомі проблеми / борг: ліміт «100 помилкових відповідей за 2 год» окремо не рахується (3 спроби на групу його не досягають).
- Наступна: T07 [sonnet]

## 2026-12-09 · T05 · авторизація фронтенду
- Зроблено: `src/api/client.ts` (`apiFetch`, `ApiError` з `status/code/detail`), `src/api/auth.ts` (`useMe` — 401/403 → `null`, `useLogin`, `useRegister`, `useLogout` з очищенням кешу); сторінки `/login`, `/register` (react-hook-form + zod, обмеження як у `RegisterIn`, повтор пароля, помилки сервера над формою); `RequireAuth` (гість → `/login?next=…`, не та роль → «Немає доступу»); `/admin` захищено роллю admin, пункт «Адмін» у навігації лише для адміна; меню користувача в шапці (Radix Dropdown: email, роль, «Вийти»), для гостя — «Увійти».
- Рішення: `next` приймається лише як внутрішній шлях (`/…`, не `//…`) — без відкритого редіректу; інші розділи не закриті, бо за SPEC §2 гість бачить їх частково — обмеження додаватимуться в задачах розділів.
- Відомі проблеми / борг: помилка виходу показується лише при повторному відкритті меню (Radix закриває меню після вибору).
- Наступна: PR 1, далі T06 [sonnet]

## 2026-12-09 · T04 · авторизація бекенду
- Зроблено: `POST /auth/register|login|logout`, `GET /me`; argon2id, JWT HS256 у httpOnly-cookie `access_token` (SameSite=Lax, Secure з `COOKIE_SECURE`, 7 діб); залежності `optional_user`, `current_user`, `require_admin`, `require_club_organizer` (за path-параметром `club_id`, лише approved organizer); заблокований → 403 `user_blocked`; rate limit входу 5/хв на IP → 429; помилки `{"detail","code"}` через `ApiError(HTTPException)`. Нові модулі в `app/core/`, `app/schemas/`, `app/services/`; фікстури БД перенесено в `tests/conftest.py` (+ `db`, `api` з rollback).
- Рішення: реєстрація одразу входить (ставить cookie); статус блокування перевіряється після пароля; адмін не має автоматичних прав організатора клубу (SPEC §2 їх не дає).
- Відомі проблеми / борг: `config.py`/`db.py` не в `app/core/`, як радить `.claude/rules/backend.md` — переносити окремо, якщо треба. Rate limit у пам'яті скидається при перезапуску. Вхід за IP: за реверс-проксі (деплой, T37) треба брати IP з `X-Forwarded-For`.
- Наступна: T05 [sonnet]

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
