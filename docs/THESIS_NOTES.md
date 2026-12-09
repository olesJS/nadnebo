# Заготовки для пояснювальної записки

Claude Code дописує сюди матеріал після задач, де він з'являється. Пишемо українською, коротко, фактами — автор потім переносить у записку своїми словами.
Розділи відповідають структурі пояснювальної записки з методички.

## Вступ
- Актуальність, мета, об'єкт, предмет, методи — див. `docs/SPEC.md` і дослідження `NadNebo_research.md` (поза репозиторієм).

## 1.1. Аналіз предметної області та інформаційних потреб
- Ролі та сценарії (SPEC §2–3).
- (дописувати: уточнення вимог, що з'явилися під час розробки)

## 1.2. Обґрунтування засобів розробки
- Стек і чому саме так (CLAUDE.md «Стек»; рішення з PROGRESS.md).
- Аналоги: Heavens-Above, N2YO, NASA Spot the Station, Stellarium Web, Clear Outside.
- (дописувати: версії бібліотек з lock-файлів після T01–T02)
- Фронтенд (T02, `frontend/package-lock.json`): React 19.3, React Router 8.5, TanStack Query 5.108, Vite 8.4, TypeScript 6.0, ESLint 10; шрифти IBM Plex через `@fontsource` (локально, без запитів до Google, кирилиця).
- Безпека (T04): argon2id (`argon2-cffi`) для паролів — переможець Password Hashing Competition, стійкий до GPU-перебору; JWT HS256 (`pyjwt`) у httpOnly-cookie `access_token` (SameSite=Lax, 7 діб) — JavaScript не бачить токен, тож XSS не може його вкрасти; rate limit входу 5/хв на IP у пам'яті (достатньо, бо бекенд — один процес); для невідомого email теж рахується argon2, щоб час відповіді не видавав зареєстровані адреси; заблокований користувач отримує 403 і при вході, і з уже виданим токеном.

## 2.1. Структура бази даних
- T03: 19 таблиць (SPEC §6), моделі SQLAlchemy 2 у `backend/app/models/`, одна міграція Alembic `backend/alembic/versions/2026_12_09_9b355d5b077d_initial_schema.py` (розширення, таблиці, 9 enum-типів, сіди). Тест `test_models_match_migration` підтверджує, що моделі й міграція збігаються (порожній diff autogenerate).
- Розширення: `citext` (email без урахування регістру), `btree_gist` (потрібне, щоб у GiST-індексі поєднати `gear_id WITH =` і `period WITH &&`).
- EXCLUDE на `gear_bookings` (F14): `EXCLUDE USING gist (gear_id WITH =, period WITH &&) WHERE (status IN ('requested','confirmed'))`. Діапазон `tstzrange` напіввідкритий `[s, e)`, тому бронювання «14:00–16:00» і «16:00–18:00» не перетинаються. Перевірку робить СУБД в одній операції — гонка двох паралельних запитів неможлива, на відміну від перевірки «SELECT, потім INSERT» у коді. Додатковий CHECK забороняє порожні й необмежені діапазони.
- `locations.grid_cell` — згенерована колонка `round(lat,1)::text || ':' || round(lon,1)::text` (STORED): ключ кешу прольотів, наприклад `49.8:24.0`; `numeric` округлює половину від нуля.
- Політики видалення: CASCADE для залежних даних користувача, клубу, події, супутника (локації, членство, реєстрації, бронювання, фото, кеш прольотів); SET NULL для `observations.location_id`, `moderated_by`, `model_settings.updated_by`; RESTRICT для авторів клубів і подій.
- ER-діаграма (основні зв'язки):

```mermaid
erDiagram
    users ||--o{ locations : has
    users ||--o{ notifications : receives
    users ||--o{ observations : writes
    users ||--o{ club_members : joins
    users ||--o{ event_registrations : registers
    users ||--o{ gear_bookings : books
    clubs ||--o{ club_members : has
    clubs ||--o{ events : holds
    clubs ||--o{ club_gear : owns
    events ||--o{ event_registrations : has
    club_gear ||--o{ gear_bookings : has
    satellites ||--o{ orbital_elements : "history of"
    satellites ||--o{ satellite_group_members : in
    satellite_groups ||--o{ satellite_group_members : contains
    satellites ||--o{ pass_predictions : predicted
    orbital_elements ||--o{ pass_predictions : "computed from"
    satellites |o--o{ observations : about
    locations |o--o{ observations : at
    observations ||--o{ observation_photos : has
```
- Окремо: `weather_forecasts` (PK grid_cell + forecast_at), `model_settings` (коефіцієнти F13), `import_runs` (журнал імпорту).

## 2.2. Алгоритми та математична модель
- Формули F1–F15 (SPEC §5).
- (після T08–T13, T20, T23: фактичні результати перевірки точності, час розрахунку, псевдокод F10 і листа очікування)

## 2.3. Проєктування вебінтерфейсу
- Дизайн-система «Графіт» (DESIGN.md), макет v2.
- (дописувати: карта сторінок, які скріншоти зробити)
- Карта сторінок (T02): `/` Небо зараз, `/passes` Прольоти, `/night` Якість ночі, `/clubs` Клуби, `/journal` Журнал, `/admin` Адмін; спільна оболонка — верхня панель (логотип, навігація, час EET/EEST та UTC через `Intl`), футер з атрибуціями джерел даних.
- Токени дизайну — CSS-змінні у `frontend/src/styles/tokens.css`, стилі компонентів — CSS Modules.
- Авторизація на клієнті (T05): токен лише в httpOnly-cookie (JS його не бачить, захист від XSS-крадіжки); стан користувача — запит TanStack Query `GET /me` (401 → гість); форми входу й реєстрації — react-hook-form + zod з тими самими обмеженнями, що й у pydantic-схемах бекенду; захищені маршрути — компонент `RequireAuth` з редіректом на `/login?next=…` (лише внутрішні шляхи, без відкритого редіректу); меню користувача — Radix Dropdown Menu.

## 3.1. Мінімальні вимоги
- (після T36)

## 3.2. Встановлення та налаштування
- (після T36/T37: з README)
- T01: бекенд і PostgreSQL 16 запускаються в Docker Compose (`make up`); бекенд — рівно один процес Uvicorn (`--workers 1`), бо планувальник APScheduler живе в процесі; налаштування — змінні середовища з `.env` через pydantic-settings; перевірка — `GET /api/v1/health` → `{"status":"ok"}`.

## 3.3. Порядок роботи (сценарії для скріншотів)
1. Гість відкриває глобус, рухає повзунок часу.
2. Гість вводить координати і бачить прольоти й купол.
3. Реєстрація, створення локації, перегляд індексу ночі.
4. Створення клубу і події з рекомендованою датою.
5. Запис на подію, переповнення, лист очікування, скасування → автопросування.
6. Бронювання телескопа, спроба перетину → конфлікт.
7. Спостереження з фото → модерація → публічна стрічка.
8. Адмін: імпорт орбіт, зміна коефіцієнта моделі, звіт XLSX.
9. Нічний режим.

## 3.4. Тестування
- (після кожного модуля: назва тесту → що перевіряє → результат; таблиця точності проти Skyfield)
- T03, `backend/tests/db/test_schema.py` (окрема БД `nadnebo_test`, міграція up → down → up): 19 таблиць; моделі = міграція; розширення; сіди; `grid_cell` на 4 прикладах; CHECK для lat/lon/bortle, подій, спостережень; email без урахування регістру; EXCLUDE: перетин відхиляє, суміжні `[)` і скасовані — дозволяє. 18 тестів пройдено.
- T04, `backend/tests/api/test_auth.py`: реєстрація (cookie httpOnly, 7 діб; дубль email без урахування регістру → 409; валідація → 422; пароль збережено як `$argon2id$`), вхід/вихід, невірний пароль і невідомий email → 401 з однаковим кодом, заблокований → 403 (і при вході, і з чинним токеном), підроблений і прострочений токен → 401, 6-та спроба входу за хвилину → 429, спостерігач на адмін-ендпоінті → 403, гість → 401, організатор лише свого клубу. 20 тестів, усього 38 пройдено.

## Список скріншотів
- (дописувати: сторінка, стан, що має бути видно)
- `/register` з помилками валідації (короткий пароль, паролі не збігаються); `/login` з помилкою «Невірний email або пароль»; шапка з відкритим меню користувача.

## Найскладніший код для додатків
- `backend/app/astro_core/passes.py` (F10), `backend/app/services/waitlist.py`, міграція з EXCLUDE.
