# Журнал прогресу

Claude Code дописує сюди запис після кожної задачі (новий запис — угорі). Формат:

```
## YYYY-MM-DD · T## · назва задачі
- Зроблено: …
- Рішення: … (чому так, якщо не очевидно зі SPEC)
- Відомі проблеми / борг: …
- Наступна: T## [model]
```

Поточний стан: **модуль 5 · `feat/passes-ui`, зроблено T17. Наступна: T18 [sonnet].**

---

## 2026-12-10 · T17 · компонент SkyDome
- Зроблено: `lib/sky.ts` (F3 `gmst82`, прецесія J2000 → дата, F12 — порт Python); `lib/sky.test.ts` (`node --test`, додано в `npm test` і `make fe-check`); спільна фікстура `backend/tests/fixtures/sky_reference_lviv.json` (еталон Skyfield) і `test_reference_case_lviv`; `api/skyData.ts` (stars.json, constellations.json); `components/SkyDome` (SVG за макетом: проєкція, кола 0/30/60°, сторони світу, зорі за mag, сузір'я з підписами UMa/Ori/Cas, траєкторія, маркер появи, анімація 12 с, «Пауза/Відтворити», панель час/Az/El/mag); тимчасова `/passes` — купол для найближчого видимого прольоту над демо-Львовом, `?at=` — небо на заданий момент; `DEMO_LOCATION` винесено в `lib/demoLocation.ts`; токени `--star-bright/mid/faint`, `--sky-grid`.
- Рішення: тест TS — вбудований `node --test` Node 24 (типи відкидаються), без нового тест-фреймворку; для цього `allowImportingTsExtensions` у tsconfig і `sky.ts` без імпортів. Траєкторія суцільна лише у видимій частині (vis_start–vis_end), решта — пунктир, mag там «не видно». Анімація — rAF з записом у DOM, без setState на кадр. Підписи сузір'їв — `--muted`, а не `#5D646E` з макета (контраст). Похибка TS проти Skyfield ≤ 0.0071°.
- Відомі проблеми / борг: `/passes` — заглушка до T18 (таблиця, локації, вибір рядка); `?at=` прибрати або залишити в T18 за рішенням автора; сервер розробки Vite, запущений до зміни tsconfig, віддає 504 «Outdated Optimize Dep» — перезапустити `make fe-dev`; назви зір у даних англійські (не показуються).
- Наступна: T18 [sonnet]

## 2026-12-10 · T16 · головна «Небо зараз»
- Зроблено: `features/home/` (`useSimClock` — зсув ±12 год і пауза; `TimeControls`; `NextPass` — відлік, поява/кульмінація/зникнення/яскравість; `AboveHorizon`); `lib/lookAngles.ts` (F4–F6 у TS), `lib/format.ts` (румби, mag, відлік), `api/passes.ts`; двоколонковий макет; `Globe` і `SatelliteCard` беруть симульований час.
- Рішення: блок індексу ночі прихований (немає `/night-scores`, модуль 6); відлік — за реальним часом, повзунок на нього не впливає; азимути появи/зникнення — з `/passes/{id}/track` на межах видимої частини; за майже одночасних прольотів показується МКС; назва об'єкта в таблиці — кнопка, що відкриває картку (доступ з клавіатури). Елевація звірена з бекендом: max 0.0002°.
- Відомі проблеми / борг: «найближчий видимий» за F8 може бути тьмяним (напр. ISIS 1, 10.5 mag — оком не видно) — подумати про поріг яскравості (T18); локація — демо «Львів», а верхня панель пише «Локацію не вибрано» (T18); на 390 px горизонтальну прокрутку дає верхня панель (T34).
- Наступна: PR 4, потім T17 [opus]

## 2026-12-10 · T15 · шар супутників
- Зроблено: `satellite.js` 6.0; `lib/orbit.ts` (OMM → satrec, геодезичне положення, швидкість, період F2, траса ±45 хв); `api/catalog.ts` (`/elements/current`, всі групи, оновлення щогодини); `components/Globe/satelliteLayer.ts` (один `THREE.Points`, кільце вибору, траса МКС, вибір кліком); `components/SatelliteCard` (назва, NORAD, висота, швидкість, нахил, період, вік даних; Esc закриває; позначка про дані старші 14 діб).
- Рішення: `satellite.js` 6, а не 7 — головний модуль 7.x тягне WASM з top-level await і `vite build` падає; точки оновлюються кожні 100 мс напряму в буфері three.js без ререндерів React; клік — найближча видима (не за глобусом) точка в радіусі 10 px; при збігу (пристиковані модулі) перемагає МКС. Звірено з бекендом (`sgp4`) на 171 об'єкті: положення ≤ 7.5 м, швидкість ≤ 1 мм/с, період = F2. Headless Chrome: ≈ 60 FPS, 0.7 мс на оновлення всіх позицій.
- Відомі проблеми / борг: супутник обирається лише мишею (з клавіатури — через таблицю «над горизонтом», T16); точка МКС не виділена окремо, її видно по трасі; супутники беруть системний час — повзунок часу (T16) має передати свій; FPS підтвердити вручну на Intel Mac.
- Наступна: T16 [sonnet]

## 2026-12-10 · T14 · реалістична Земля
- Зроблено: `scripts/fetch_textures.py` + `make textures` → `frontend/public/textures/earth-day.jpg` (Blue Marble NG, грудень 2004) і `earth-night.jpg` (Black Marble 2016), обидві 4096×2048 JPEG; `react-globe.gl` 2.38 + `three` 0.187; `components/Globe` (ShaderMaterial день/ніч за напрямком на підсонячну точку, атмосфера `--globe-atmosphere`, позначка локації HTML-елементом, ховається за глобусом); `api/sky.ts` `useSubsolarPoint` (`/sky/sun`, щохвилини або для заданого `at`); головна `/` показує глобус; атрибуція NASA Earth Observatory у README і футері.
- Рішення: старий хост eoimages.gsfc.nasa.gov не відповідає — джерела з assets.science.nasa.gov; Pillow ставиться лише на час запуску скрипта (`uv run --with pillow`), залежності бекенду не змінено; у шейдері нормаль у світових координатах (three-globe повертає меш), напрям на Сонце — через `getCoords` бібліотеки, межа — cos(зенітної відстані) = 0, перехідна смуга ±6° (громадянські сутінки); позначка — HTML, бо шрифти three.js без кирилиці; pixel ratio ≤ 2. Межу перевірено знімком headless Chrome: 2026-12-09 22:18 UTC, підсонячна точка (−22.88°, −156.44°), межа на екваторі ≈ −66.4° — збігається.
- Відомі проблеми / борг: локацій у фронтенді ще немає (T18) — позначка на заглушці «Львів»; бандл > 500 кБ через three.js (розбити `import()` для глобуса під час T34); червоний фільтр текстур для нічного режиму — T34; FPS виміряти вручну на Intel Mac.
- Наступна: T15 [sonnet]

## 2026-12-09 · T13 · зорі й Сонце для фронтенду
- Зроблено: `astro_core/stars.py` (F12 `hour_angle_to_horizontal`, `star_look_angles`; прецесія `precess_from_j2000`), `sun.py` `subsolar_point`; `GET /api/v1/sky/sun?at=` (за замовчуванням — зараз, наївний час → 422); `scripts/build_sky_data.py` + `make sky-data` → `frontend/public/data/stars.json` (523 зорі, mag ≤ 4.0, 250 з назвами) і `constellations.json` (89 фігур); атрибуція у README. Тести `tests/astro/test_stars.py` (проти Skyfield max 0.0084°), `tests/api/test_sky.py`.
- Рішення: додано прецесію J2000 → дата (IAU 1976) як крок F12 — без неї похибка 0.43°, вимога 0.05° недосяжна; координати в JSON — J2000 у градусах (ra 0–360), фронтенд має робити ту саму прецесію або миритися з ~0.4°; джерела закріплені на SHA комітів; скрипт запускається в контейнері бекенду (httpx, той самий User-Agent).
- Відомі проблеми / борг: назви зір — англійські з HYG; підписи сузір'їв (назви, позиції) не входять у `constellations.json` — додати під час купола неба, якщо знадобиться; `scripts/` не покривається `make lint` (перевірено ruff вручну).
- Наступна: PR 3, потім T14 [opus]

## 2026-12-09 · T12 · сервіс прольотів і API
- Зроблено: `astro_core/track.py` (`sample_track` — Az, El, F11-яскравість, F8-видимість кожні 10 с; `min_visible_magnitude`), `ecef_to_teme` у `frames.py` (F4 навпаки, для фазового кута); `services/passes.py` (кеш у `pass_predictions` за `grid_cell`, `compute_cell`, `refresh_cell`, `recompute_location_cells`, `list_passes`, `pass_track`); `GET /passes?location_id=&days=&max_mag=` (лише власні локації), `GET /passes/point?lat=&lon=` (гість), `GET /passes/{id}/track`; `import_all` після успішного імпорту перераховує клітинки з локаціями. Тести `tests/api/test_passes.py`, `tests/astro/test_track.py`.
- Рішення: проліт рахується для центру клітинки на рівні моря (похибка ≤ ~0.05° координат); у кеші всі прольоти, API віддає лише видимі (`vis_start_at` не null); `min_magnitude` — по видимій частині, `null` для об'єктів без `std_magnitude` (фільтр `max_mag` їх не відкидає); свіжість кешу: гість/локація — не старіше 6 год, після імпорту — новіше за `max(fetched_at)` елементів (тому два задачі груп поспіль не рахують двічі); один глобальний lock на розрахунок (бекенд — один процес); елементи старші 14 діб не прогнозуються; траса повертає mag = `null` у тіні Землі.
- Відомі проблеми / борг: порожній результат клітинки не кешується (немає рядків-маркера) — перераховується при кожному запиті; id прольоту змінюється після перерахунку (старий id → 404 `pass_not_found`); перший запит гостя в новій клітинці блокується на ~4–5 с; обмеження частоти для `/passes/point` не робилось (не в SPEC).
- Наступна: T13 [opus]

## 2026-12-09 · T11 · яскравість F11 і сід std_magnitude
- Зроблено: `app/astro_core/magnitude.py` (F11 `phase_angle` — β при супутнику, `apparent_magnitude` → `None` без m_std, +∞ при β = 180°); `app/ingest/std_magnitude.py` — 27 об'єктів з `quicksat.mag` МакКанца (2026-09-14), `apply_std_magnitudes` заповнює лише порожні `std_magnitude` + `std_mag_source`, викликається в кожному імпорті CelesTrak і вручну `python -m app.ingest.std_magnitude`. Тести `tests/astro/test_magnitude.py` (граничні випадки, β проти Skyfield max 0.0074°), `tests/ingest/test_std_magnitude.py`.
- Рішення: сід скриптом, а не міграцією — на момент міграції таблиця `satellites` порожня (рядки з'являються з імпортом); не перезаписуємо наявні значення, щоб не губити майбутні правки адміна; конвенція МакКанца (1000 км, фаза 50 %) збігається з нормуванням F11 (−0.753).
- Відомі проблеми / борг: для CSS (48274) і модулів станцій у `quicksat.mag` величини немає → `null`; спалахи й обертання ступенів не моделюються.
- Наступна: T12 [sonnet]

## 2026-12-09 · T10 · пошук прольотів
- Зроблено: `app/astro_core/propagation.py` (F1 `satrec_from_omm`, `propagate_many` через `SatrecArray`, `propagate`, NaN при помилці SGP4, `is_stale` > 14 діб, `MAX_HORIZON` 7 діб; F2 `orbit_parameters`), `passes.py` (F10 `find_passes` → список `Pass`: схід/кульмінація/захід, Az сходу/заходу, max El у радіанах, межі видимої частини за F8 з кроком 10 с); константа μ. Тести `tests/astro/test_propagation.py`, `test_passes.py`: 703 прольоти проти Skyfield `find_events` у 4 точках, max |Δt| 0.53 с; бенчмарк 150 × 7 діб — 3.8 с.
- Рішення: схід/захід — перетин El = 10° (поріг F8), як у Skyfield з `altitude_degrees=10`; уточнюються всі максимуми сітки вище 8°, щоб не пропускати дотичні прольоти; незавершені на межах вікна прольоти відкидаються; уточнення векторизоване по всіх прольотах одного супутника, сітка — блоками по 32 супутники (пам'ять).
- Відомі проблеми / борг: `vis_*` — перший і останній видимий відлік, розрив усередині (вхід у тінь і вихід) не розрізняється; для нецентрованих на сітці дуже коротких (< 1 хв) прольотів з піком нижче 8° на сітці можливий пропуск — на практиці не трапився.
- Наступна: T11 [opus]

## 2026-12-09 · T09 · Сонце, сутінки, тінь
- Зроблено: `app/astro_core/sun.py` (F7 `sun_position_teme` — вектор Сонця в км, екваторіальна система дати; `sun_look_angles` через F4+F6, з паралаксом), `visibility.py` (F9 `is_sunlit` — циліндрична тінь, R_E = 6378.137 км; F8 `is_visible` з порогами El ≥ 10°, El☉ ≤ −6°); константи `EARTH_RADIUS_KM`, `AU_KM`. Тести `tests/astro/test_sun.py`, `test_visibility.py`: Сонце проти Skyfield + DE421 (геоцентрично і Az/El, по 1000 моментів 2020–2030), освітленість проти `is_sunlit` Skyfield на 1000 вибірках, геометрія циліндра, таблиця істинності F8.
- Рішення: вектор F7 вважаємо TEME (різниця середнього й істинного рівнодення ≤ 1.1″), тож він напряму поєднується з виходом SGP4; DE421 для еталону завантажується один раз у `backend/data/ephemeris/` (у `.gitignore`), фікстура `eph` у `tests/astro/conftest.py`.
- Відомі проблеми / борг: перший запуск тестів на новій машині потребує мережі (~17 МБ DE421); поріг астрономічної темряви (−18°) додасться у F13.
- Наступна: T10 [opus]

## 2026-12-09 · T08 · час і системи координат
- Зроблено: `app/astro_core/` — `constants.py` (WGS-84), `timescale.py` (F3: `ensure_utc`, `julian_date` → (jd, fr), `gmst82`), `frames.py` (F4 `teme_to_ecef`, F5 `geodetic_to_ecef`, F6 `ecef_to_enu`, `look_angles` → Az, El, range); усе векторизовано numpy. Залежності: `numpy`, `sgp4` (runtime), `skyfield` (dev). Фікстура `tests/fixtures/omm_sample.json` — 6 реальних OMM (ISS, HST, CSS, TERRA, SL-16 R/B, ISIS 1 з e = 0.17). Тести `tests/astro/`: JD проти `sgp4.api.jday`, GMST проти `skyfield.sgp4lib.theta_GMST1982` і прикладу Вальядо 3-5, F5 проти `wgs84`, Az/El проти Skyfield на 1000 випадкових моментах/локаціях.
- Рішення: UT1 ≈ UTC (|UT1−UTC| < 0.9 с, зараз ≈ 0.1 с); у тестах Skyfield створено з ΔT = 69.184 с (UT1 = UTC), щоб перевіряти саму математику, а не таблиці IERS. Az порівнюється лише при |El| < 85° (біля зеніту не визначений).
- Відомі проблеми / борг: швидкість у ECEF (ω×r) не рахується — поки не потрібна.
- Наступна: T09 [opus]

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
