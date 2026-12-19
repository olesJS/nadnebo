# НадНебо

Курсова робота: вебсистема відстеження супутників і планування астрономічних спостережень. Автор працює сам, з тобою.
- Що будуємо: `docs/SPEC.md` (читай лише потрібний розділ, файл великий).
- Порядок робіт: `docs/PLAN.md`. Поточний стан: `docs/PROGRESS.md`.
- Вигляд: `docs/DESIGN.md`.
- Нову задачу починає автор командою `/next-task`.

## Мова
- Відповідай автору **українською**.
- Код, коментарі, назви, повідомлення комітів і PR — **англійською**.
- Тексти інтерфейсу — українською.

## Стек
- Бекенд: Python 3.12 (лише в Docker), FastAPI, SQLAlchemy 2 **синхронно** + psycopg 3, Alembic, APScheduler, `sgp4`, numpy, Pillow, openpyxl, argon2. Пакети — `uv`.
- БД: PostgreSQL 16 у Docker, розширення `btree_gist`.
- Фронтенд: React + TypeScript + Vite, React Router, TanStack Query, react-hook-form + zod, Radix Primitives, react-globe.gl + satellite.js, CSS Modules + CSS-змінні з `tokens.css`. Без Tailwind і без готових тем компонентів.
- Тести: pytest (бекенд), `tsc --noEmit` + ESLint (фронтенд). Skyfield — dev-залежність для тестів-еталонів.

## Команди
- `make up` / `make down` / `make logs` — db + backend у Docker.
- `make migrate`, `make revision m="message"` — Alembic.
- `make test` — усі тести бекенду; один файл: `make test t=tests/astro/test_passes.py`.
- `make lint` — ruff check + format check.
- `make fe-install`, `make fe-dev` — фронтенд **на Mac, поза Docker** (Node 24).
- `make fe-check` — tsc + ESLint.
- `make check` — усе разом. Має бути зеленим перед кожним комітом.
- `make import`, `make seed` — ручний імпорт CelesTrak, демо-дані.

## Git і PR
- `main` змінюється лише через PR. Кожен модуль PLAN.md — своя гілка (`feat/...`), кожна задача — один коміт.
- Повідомлення коміту: Conventional Commits, англійською, з номером задачі: `feat(astro): add pass search with bisection [T10]`.
- Після останньої задачі модуля: `git push -u origin <branch>` і `gh pr create --base main` з описом (задачі, що перевірити вручну). **Не мерджи** — мерджить автор кнопкою «Create a merge commit».
- Без трейлерів співавторства, без згадок про AI в комітах і PR (налаштовано в `.claude/settings.json`).
- Ніколи не комить `.env`, дампи БД, завантажені фото, `node_modules`, великі бінарні файли, крім текстур і JSON у `frontend/public/`.

## Правила, яких не видно з коду
- **Бекенд — рівно один процес Uvicorn** (`--workers 1`). APScheduler живе в процесі; кілька процесів = подвійний імпорт і бан від CelesTrak.
- **CelesTrak:** не частіше 1 разу на 2 год на групу; успіх лише HTTP 200; не більше 3 спроб; усе пишеться в `import_runs`. Браузер ніколи не звертається до CelesTrak чи Open-Meteo напряму.
- **Час:** у БД і API лише UTC; на фронтенді показ у `Europe/Kyiv` через `Intl`. Ніяких захардкоджених зсувів.
- **Математика:** власна в `backend/app/astro_core/`; бібліотека `sgp4` лише для пропагації (F1). Skyfield — лише в тестах і в скрипті `make accuracy` (генерує статичний JSON для сторінки «Точність»), **виняток**: Місяць у F13. Кожна формула позначена коментарем `# F<n>` згідно SPEC §5.
- **Обсяг:** не додавай нічого зі SPEC §1.2 «Що не входить» і нічого понад поточну задачу. Ідея на майбутнє → рядок у PROGRESS.md «Відомі проблеми / борг».
- **Дизайн:** нові екрани — лише за `docs/DESIGN.md` і макетом; без градієнтів, тіней, емодзі, великих радіусів.
- Перетин бронювань перевіряє БД (EXCLUDE), а не лише код. Не прибирай обмеження заради «спрощення».

## Середовище автора (пастки)
- macOS 12 Monterey, Intel. Не пропонуй оновлювати Docker Desktop, VS Code чи macOS.
- Системний Python 3.15 — **не використовуй** для проєкту; бекенд-команди лише через `make` (Docker).
- Файли, змонтовані з Mac у Docker, працюють повільно: фронтенд і `node_modules` — поза Docker.
- Тариф Pro: економ токени. Не читай великі файли повністю без потреби, не запускай субагентів без причини, не роби `/code-review`.

## Перевірка роботи
- Задача готова, коли виконано всі пункти «Готово, коли» з PLAN.md і `make check` зелений.
- Stop-хук (`scripts/check.sh`) автоматично запускає перевірки, якщо є незакомічені зміни.
- Для UI-задач опиши автору, що відкрити і на що подивитися в браузері.
