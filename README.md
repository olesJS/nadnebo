# НадНебо

Вебсистема відстеження штучних супутників Землі та планування астрономічних спостережень. Курсова робота з дисципліни «Вебтехнології та розробка вебзастосувань».

Гість бачить глобус з поточними положеннями супутників, прольоти над обраною точкою й купол неба. Зареєстрований спостерігач зберігає локації, дивиться індекс якості ночі, вступає в клуби, записується на події, бронює обладнання клубу й веде журнал спостережень з фото. Адміністратор керує каталогом, імпортом і модерацією.

## Документація
- [Специфікація](docs/SPEC.md) · [Дизайн-система](docs/DESIGN.md) · [План](docs/PLAN.md) · [Прогрес](docs/PROGRESS.md)

## Що потрібно
| Що | Версія / обсяг | Навіщо |
|---|---|---|
| Docker Desktop з Compose v2 | 4 ГБ пам'яті для Docker | PostgreSQL 16 і бекенд (Python 3.12) |
| Node.js і npm | Node 24 | фронтенд (Vite), працює поза Docker |
| git, make | будь-які сучасні | клон і команди нижче |
| Браузер з WebGL | Chrome, Firefox, Safari або Edge останніх версій | глобус |
| Інтернет | — | орбіти CelesTrak, погода Open-Meteo, ефемериди JPL DE421 |
| Вільні порти | 8000 (API), 5173 (фронтенд) | — |
| Диск | ≈ 2 ГБ | образи Docker, `node_modules`, БД |

Python і PostgreSQL на комп'ютер ставити не потрібно: вони працюють лише в контейнерах.

## Запуск з нуля
```bash
git clone https://github.com/olesJS/nadnebo.git && cd nadnebo
cp .env.example .env
```
Відкрийте `.env` і задайте щонайменше:
- `POSTGRES_PASSWORD` і той самий пароль у `DATABASE_URL`;
- `JWT_SECRET` — випадковий рядок: `openssl rand -hex 32`;
- `ADMIN_EMAIL`, `ADMIN_PASSWORD` — обліковий запис адміністратора (пароль від 8 символів);
- `DEMO_PASSWORD` — пароль демо-акаунтів (порожній — `make seed` згенерує й надрукує його один раз).

Далі по порядку:
```bash
make migrate      # схема БД (вперше також збирає образ бекенду, кілька хвилин)
make up           # PostgreSQL + бекенд, API на http://localhost:8000
make import       # орбіти з CelesTrak (групи stations і visual) і прогноз погоди
make ephemeris    # ефемериди DE421 (~17 МБ) для Місяця в індексі ночі
make seed         # адміністратор з .env і демо-клуб «Зоряний Лев»
make fe-install   # залежності фронтенду
make fe-dev       # фронтенд на http://localhost:5173
```
Перевірка бекенду: `curl http://localhost:8000/api/v1/health` → `{"status":"ok"}`.

Порядок важливий: `make migrate` до `make up`, бо планувальник імпорту під час старту бекенду читає групи супутників з БД. Якщо бекенд уже стартував на порожній БД, після міграції перезапустіть його: `docker compose restart backend`.

### Демо-акаунти
| Email | Роль | Пароль |
|---|---|---|
| значення `ADMIN_EMAIL` | адміністратор | `ADMIN_PASSWORD` |
| `organizer@demo.example.com` | організатор клубу «Зоряний Лев» | `DEMO_PASSWORD` |
| `andriy@demo.example.com`, `olena@demo.example.com`, `taras@demo.example.com` та ще 5 | учасники клубу | `DEMO_PASSWORD` |
| `dmytro@demo.example.com` | заявка на вступ, чекає рішення | `DEMO_PASSWORD` |

Повторний `make seed` нічого не дублює. Усі демо-записи мають позначку «(демо)».

### Що відбувається у фоні
- Бекенд — рівно один процес Uvicorn (`--workers 1`): планувальник імпорту працює всередині процесу.
- Орбіти оновлюються за розкладом групи, але не частіше ніж раз на 2 год на групу (правило CelesTrak); ручний запуск частіше записується як «пропущено». Погода — раз на 3 год (не частіше ніж раз на годину на клітинку) для клітинок, де є збережені локації; нова локація одразу отримує прогноз.
- Прольоти рахуються на сервері й кешуються за клітинкою 0,1° × 0,1°; перший запит для нової точки триває кілька секунд.
- Час у БД і API — UTC, в інтерфейсі — київський.

## Команди
| Команда | Що робить |
|---|---|
| `make up` / `make down` / `make logs` | запустити, зупинити, дивитися журнали Docker |
| `make migrate` | застосувати міграції Alembic |
| `make import` | імпорт CelesTrak і Open-Meteo вручну |
| `make seed` | демо-дані |
| `make test` | тести бекенду (окрема БД `nadnebo_test`); один файл: `make test t=tests/astro/test_passes.py` |
| `make lint` | ruff check + format check |
| `make fe-check` | tsc, ESLint і тести фронтенду |
| `make check` | усе разом |

Дані зберігаються в томах Docker (`pgdata` — БД, `media` — фото спостережень) і переживають `make down`. Повністю видалити їх: `docker compose down -v`.

## Типові проблеми
- **Порт 8000 або 5173 зайнятий.** Зупиніть інший процес; Vite у такому разі сам візьме наступний порт (5174) і напише його в терміналі.
- **Перше відкриття «Якості ночі» довго вантажиться.** Не виконано `make ephemeris`: бекенд завантажує DE421 під час запиту.
- **У журналі імпорту «пропущено».** Минуло менше 2 год від успішного запиту до CelesTrak; це захист від блокування, дані в БД лишаються.
- **`make import` для погоди нічого не записав.** Прогноз імпортується лише для клітинок зі збереженими локаціями; він з'явиться після створення першої локації.

## Атрибуції
Orbital data: CelesTrak · Weather: Open-Meteo.com (CC BY 4.0) · Earth imagery: NASA Earth Observatory · Star data: HYG Database (CC BY-SA 4.0) · Constellations: d3-celestial (BSD-3-Clause).

Каталог неба у `frontend/public/data/` згенеровано командою `make sky-data` (джерела закріплені на конкретних комітах):
- `stars.json` — похідний від [HYG Database v4.1](https://github.com/astronexus/HYG-Database) © David Nash, поширюється за ліцензією CC BY-SA 4.0;
- `constellations.json` — лінії сузір'їв з [d3-celestial](https://github.com/ofrohn/d3-celestial) © Olaf Frohn, BSD-3-Clause.

Текстури Землі у `frontend/public/textures/` (4096×2048) згенеровано командою `make textures`, зображення — NASA Earth Observatory:
- `earth-day.jpg` — Blue Marble: Next Generation з рельєфом і батиметрією, грудень 2004 (Reto Stöckli, NASA Earth Observatory);
- `earth-night.jpg` — Black Marble 2016 (Joshua Stevens, NASA Earth Observatory, дані Suomi NPP VIIRS).
