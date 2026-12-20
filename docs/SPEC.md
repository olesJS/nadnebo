# НадНебо — специфікація (варіант Lite)

Тема курсової: «Веб-орієнтована система відстеження штучних супутників Землі та планування астрономічних спостережень».
Дисципліна: Вебтехнології та розробка вебзастосувань. Здача звіту: 03.01.2027. Демонстрація: тиждень 11–17.01.2027.

Цей документ — єдине джерело правди про те, ЩО будуємо. Як працювати — у `CLAUDE.md`. Порядок робіт — у `docs/PLAN.md`. Вигляд — у `docs/DESIGN.md`.

---

## 1. Обсяг

### 1.1. Що входить (Lite)
- 3D-глобус ~400 супутників (групи CelesTrak `stations`, `visual`, `gnss`, `science`), реалістична Земля (текстури NASA, межа дня/ночі), повзунок часу ±12 год; фільтри за групою, типом орбіти (F16) і пошуком; траса й зона видимості обраного супутника (F17).
- Прогноз видимих прольотів на 7 днів для локації користувача (власна математика, §5).
- Купол неба: справжні зорі (HYG, до 4.0 mag) і лінії сузір'їв, траєкторія прольоту, анімація з оцінкою яскравості.
- Індекс якості ночі (хмарність Open-Meteo + Місяць + світлове забруднення + тривалість темряви), тепловий календар ночей.
- Клуби, події з лімітом місць і листом очікування (автопросування), рекомендація дати події.
- Оренда обладнання клубу з захистом від перетину бронювань на рівні БД.
- Журнал спостережень з фото, модерація адміністратором.
- Сповіщення в застосунку (дзвіночок, опитування раз на 60 с).
- Адмін-панель: користувачі, каталог супутників (стандартна яскравість), налаштування моделі, журнал імпорту.
- Звіт клубу за місяць у XLSX.
- Нічний (червоний) режим інтерфейсу.
- Сторінка «Точність» з похибками власних розрахунків проти Skyfield (модуль 13).
- «Моє місце» (Geolocation API браузера), експорт прольоту й події в календар (.ics), «Прочитати все» у сповіщеннях (модуль 14).

### 1.2. Що НЕ входить (не реалізовувати без явної вказівки автора)
Web Push, WebSocket, PWA/офлайн, компас «наведи телефон», Starlink і група `active`, космічна погода і полярне сяйво, запуски ракет, AI-гід, email, коментарі, PDF-звіти, геокодинг адрес (на відміну від визначення координат браузером — воно входить, §3 М2), автовизначення класу Бортля, CI/CD, окрема роль модератора.

---

## 2. Ролі

| Роль | Як визначається | Права |
|---|---|---|
| Гість | не автентифікований | глобус, каталог, прогноз прольотів для однієї точки (lat/lon без збереження), публічні спостереження, список клубів і подій |
| Спостерігач | `users.role = 'observer'` | + свої локації, журнал спостережень, вступ до клубів, запис на події, бронювання обладнання, сповіщення |
| Організатор клубу | `club_members.club_role = 'organizer'` для конкретного клубу | + керування своїм клубом: заявки на вступ, події, відмітка присутності, обладнання, підтвердження бронювань, звіт XLSX |
| Адміністратор | `users.role = 'admin'` | + модерація спостережень, користувачі (блокування, роль), каталог супутників, `model_settings`, журнал імпорту, ручний запуск імпорту |

Організатор — роль усередині клубу, а не системна. Користувач може бути організатором одного клубу і учасником іншого. Хто створює клуб, стає його організатором.

---

## 3. Модулі та поведінка

### М1. Глобус (`/`)
- Земля: денна текстура NASA Blue Marble + нічна Black Marble (4096×2048), змішування шейдером за підсонячною точкою (§5.5), атмосферне світіння.
- Супутники: OMM з `/api/v1/elements/current`, пропагація `satellite.js` у браузері, оновлення позицій ~10 раз/с, один шар точок. Клік — картка (назва, NORAD, висота, швидкість, нахил, період, вік даних).
- Траса обраного супутника (±1 оберт; без вибору — МКС) і його зона видимості для El ≥ 10° (F17), позначка обраної локації. У картці — тип орбіти (F16) і радіус зони видимості.
- Фільтри: група, тип орбіти (LEO / MEO / GEO / HEO), пошук за назвою чи NORAD, «лише обрані»; стан у URL; лічильник «показано N з M». Супутники з `is_featured` мають постійний підпис і стоять першими в пошуку.
- Повзунок часу ±12 год, кнопка пауза/відтворення.
- Праворуч: зворотний відлік до найближчого видимого прольоту (лише об'єкти з відомою яскравістю), індекс поточної ночі, таблиця «над горизонтом зараз» з тими самими фільтрами, що й глобус, плюс мінімальна висота 0° / 10° / 30° (`minEl=`), лічильник «N з M».

### М2. Прольоти (`/passes`)
- Таблиця видимих прольотів на 7 днів для обраної локації: дата, час появи, об'єкт, макс. елевація, азимут появи/зникнення, мінімальна зоряна величина. Прольоти рахуються лише для супутників з типом орбіти LEO (F16): MEO, GEO і HEO оком не видно, вони лишаються на глобусі.
- Фільтр «лише яскравіше за N mag». Об'єкти без `std_magnitude` за замовчуванням сховано; перемикач «Показати з невідомою яскравістю» (стан у URL, `unknown=1`) показує їх з позначкою «яскравість невідома» за будь-якого фільтра яскравості.
- Фільтри групи (лише групи, де є LEO-об'єкти) і пошуку за назвою чи NORAD (`group=`, `q=` в URL), лічильник «N з M» і «Скинути фільтри».
- Таблиця показує до 200 рядків; кнопка «Показати ще» додає наступні 200 (щоб довга таблиця не блокувала сторінку).
- Купол неба (М3) для обраного прольоту.
- Гість: ввести lat/lon вручну. Спостерігач: вибір зі своїх локацій.
- Додаткові фільтри: мінімальна висота кульмінації, вікно «сьогодні / 3 доби / 7 діб»; стан у URL.
- «Моє місце»: кнопка (без автозапиту при відкритті), Geolocation API, координати округлюються до 0.1°; відмова чи помилка — пояснення й ручне введення; спостерігач може зберегти місце як локацію.
- «У календар» (.ics) для прольоту.

### М3. Купол неба (компонент)
- Азимутальна рівнопроміжна проєкція, зеніт у центрі, кола 30° і 60°, **північ угорі, схід ліворуч** (погляд угору).
- Зорі HYG до 4.0 mag (розмір точки від mag), лінії сузір'їв, підписи кількох сузір'їв.
- Положення зір рахуються для локації й моменту кульмінації (§5.11).
- Траєкторія прольоту, маркер початку, анімована точка; поточні час, азимут, елевація, mag.

### М4. Якість ночі (`/night`)
- Індекс 0–100 на 7 ночей (§5.9), розклад на складові, погодинні смуги хмарності в темний час.
- Тепловий календар ночей.

### М5. Клуби та події (`/clubs`, `/clubs/:id`, `/events/:id`)
- Клуб: створення (творець стає організатором), заявка на вступ → організатор приймає/відхиляє.
- Подія: CRUD для організатора; місткість; запис; лист очікування FIFO з автопросуванням (§5.12); відмітка присутності після події.
- Рекомендація дати: для діапазону дат ранжування ночей (§5.13).
- Сповіщення: переведено з листа очікування; заявку в клуб прийнято/відхилено.

### М6. Оренда обладнання (на сторінці клубу та події)
- Обладнання клубу: CRUD для організатора.
- Бронювання на інтервал часу; таймлайн з вибором початку/кінця кліком; перетин заборонений обмеженням БД (§6, `gear_bookings`); API повертає 409 з даними конфліктного бронювання.
- Статуси: `requested` → `confirmed` (організатор) → `returned`; або `cancelled`.

### М7. Журнал спостережень (`/journal`)
- Запис: об'єкт (супутник з каталогу або вільний текст), час, локація, оцінка 1–5, нотатки, до 3 фото (JPEG/PNG/WebP, ≤ 8 МБ, перекодування Pillow, довга сторона ≤ 2000 px, випадкові імена файлів).
- Видимість: `private` (лише автор) або `public` (після схвалення модератором).
- Модерація (адміністратор): черга `pending`, схвалити / відхилити з причиною → сповіщення автору.

### М8. Адмін-панель (`/admin`)
Користувачі (роль, блокування) · Каталог супутників (стандартна яскравість + джерело, «рекомендований») · Групи · `model_settings` · Журнал імпорту + ручний запуск.

### М9. Сповіщення
Таблиця `notifications`; дзвіночок у шапці; опитування `GET /notifications?unread=1` раз на 60 с; позначити прочитаним.

### М10. Звіт
XLSX «Звіт клубу за місяць»: події, записано / прийшло / не прийшло, заповненість, бронювання обладнання. `openpyxl`.

### М11. Доповнення (модулі 13–14)
- Сторінка «Точність» (`/accuracy`): таблиця перевірок «вимога — max — середня — N» зі смужкою max / вимога. Дані — статичний `backend/app/data/accuracy.json`, який генерує `make accuracy` (Skyfield лише в цьому скрипті й тестах).
- «У календар» (.ics) на сторінці події клубу.
- «Прочитати все» в дзвіночку сповіщень.
- Іконка сайту (favicon) у стилі логотипа.

---

## 4. Джерела даних

| Джерело | Що | Доступ і правила | Розклад |
|---|---|---|---|
| CelesTrak GP | OMM JSON: `https://celestrak.org/NORAD/elements/gp.php?GROUP=<g>&FORMAT=json` | без ключа; домен `.org`; **не частіше 1 разу на 2 год на групу**; успіх лише HTTP 200; на помилку максимум 2–3 повтори, далі стоп і запис в `import_runs`; ліміт 100 помилкових відповідей за 2 год | `stations`, `visual` — кожні 6 год; `gnss`, `science` — кожні 12 год |
| Open-Meteo | `https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high&forecast_days=7&timezone=UTC` | без ключа; < 10 000 запитів/добу, некомерційне використання, атрибуція CC BY 4.0 | кожні 3 год для клітинок, де є локації |
| HYG Database v4.x | зорі (ra, dec, mag, назви) | CSV, CC BY-SA 4.0 | одноразово, скриптом → `frontend/public/data/stars.json` |
| d3-celestial data | лінії сузір'їв (GeoJSON) | BSD-3-Clause | одноразово → `frontend/public/data/constellations.json` |
| NASA Visible Earth | Blue Marble (день), Black Marble (ніч) | безкоштовно, обов'язковий підпис NASA | одноразово, 4096×2048 → `frontend/public/textures/` |
| JPL DE421 (Skyfield) | Місяць (та еталон у тестах) | файл ефемериди | одноразово, кеш у Docker-томі |

Атрибуції у футері: «Orbital data: CelesTrak · Weather: Open-Meteo.com (CC BY 4.0) · Earth imagery: NASA · Star data: HYG Database (CC BY-SA 4.0) · Constellations: d3-celestial».

Браузер **ніколи** не звертається до CelesTrak чи Open-Meteo напряму — лише до нашого API.

---

## 5. Математична модель

Нумерація формул F1–F15 використовується в коді (коментарі), тестах і пояснювальній записці.
Усі часи — UTC. Усередині модуля — км і радіани; на межі API — градуси.

Константи: μ = 398600.4418 км³/с², R_E = 6378.137 км, WGS-84: a = 6378.137 км, f = 1/298.257223563, e² = f(2 − f).

- **F1. Пропагація SGP4.** Бібліотека `sgp4` (`Satrec`, `SatrecArray`, модуль `omm`). Результат — **r**, **v** у TEME. Не прогнозувати далі 7 діб від поточного моменту; елементи старші 14 діб позначати застарілими.
- **F2. Похідні параметри.** T = 1440 / n [хв]; a = (μ/n²)^(1/3); h_a = a(1+e) − R_E; h_p = a(1−e) − R_E.
- **F3. Юліанська дата і GMST (IAU-82).** θ = 67310.54841 + (876600·3600 + 8640184.812866)·T + 0.093104·T² − 6.2·10⁻⁶·T³ [с], T — юліанські століття від J2000.0; θ → радіани mod 2π.
- **F4. TEME → ECEF.** r_ECEF = R_z(θ)·r_TEME (рух полюсів нехтуємо).
- **F5. Геодезичні → ECEF.** N = a/√(1 − e²sin²φ); x = (N+h)cosφcosλ; y = (N+h)cosφsinλ; z = (N(1−e²)+h)sinφ.
- **F6. ECEF → ENU → (Az, El).** ρ = r_sat − r_obs; ENU-поворот; El = asin(U/|ρ|); Az = atan2(E, N), 0° = північ, за годинниковою стрілкою.
- **F7. Положення Сонця (низька точність).** D = JD − 2451545.0; L = 280.460° + 0.9856474°D; g = 357.528° + 0.9856003°D; λ = L + 1.915°sin g + 0.020°sin 2g; ε = 23.439° − 0.0000004°D; далі екваторіальні → ECI.
- **F8. Умови видимості.** El_sat ≥ 10° ∧ El_☉ ≤ −6° ∧ супутник освітлений.
- **F9. Тінь Землі (циліндр).** s = r·ŝ☉; у тіні ⇔ s < 0 ∧ |r − s·ŝ☉| < R_E.
- **F10. Пошук прольотів.** Лише для супутників з типом орбіти LEO за F16. Сітка Δt = 60 с на [t₀, t₀+7 діб]; зміни знаку El(t) − 10°; уточнення сходу/заходу бісекцією до 1 с; кульмінація — золотий переріз; видима частина — за F8 на кроці 10 с. Складність O(|S|·T/Δt), векторизація через `SatrecArray`. У кеш записуються лише прольоти з видимою частиною; клітинка без жодного видимого прольоту зберігає один невидимий як позначку часу розрахунку.
- **F11. Зоряна величина.** m = m_std + 5·lg(ρ/1000 км) − 2.5·lg((1 + cos β)/2) − 0.753; β — фазовий кут при супутнику. Якщо `std_magnitude` немає — `null`.
- **F12. Екваторіальні → горизонтальні (зорі).** LST = GMST + λ; H = LST − α; sin h = sin δ sin φ + cos δ cos φ cos H; Az = atan2(−cos δ sin H, sin δ cos φ − cos δ sin φ cos H).
- **F13. Індекс якості ночі.** Лише години астрономічної темряви (Сонце < −18°):
  Q = 100·w_c·w_m·w_l·w_d; w_c = 1 − mean(C_eff)/100, C_eff = max(C_low, C_mid, k_h·C_high); w_m = 1 − k_m·f_☾·τ_☾; w_l = 1 − (B−1)/k_l; w_d = min(1, T_dark/T_ref).
  f_☾ — освітлена частка Місяця, τ_☾ — частка темного часу з Місяцем над горизонтом (Місяць і f_☾ — через Skyfield + DE421, **єдиний виняток** з правила «Skyfield лише в тестах»). Коефіцієнти k_h = 0.5, k_m = 0.6, k_l = 12, T_ref = 6 год — у `model_settings`.
- **F14. Перетин інтервалів бронювань.** [s₁, e₁) ∩ [s₂, e₂) ≠ ∅ ⇔ s₁ < e₂ ∧ s₂ < e₁. Забезпечується EXCLUDE-обмеженням БД.
- **F15. Рейтинг ночей для події.** score = 0.7·Q + 0.3·min(100, 20·P), P — кількість видимих прольотів яскравіших за 3.0 mag у вікні події.
- **F16. Тип орбіти** (з F2, перевірки саме в такому порядку): GEO, якщо |T − 1436 хв| ≤ 10 хв ∧ e < 0.01 ∧ i < 5°; HEO, якщо e > 0.25; LEO, якщо h_p < 2000 км; інакше MEO.
- **F17. Зона видимості.** Кутовий радіус кола на поверхні Землі, звідки супутник на висоті h видно вище El_min: ψ = arccos(R_E / (R_E + h) · cos El_min) − El_min; радіус по поверхні d = R_E · ψ. Земля — сфера R_E (похибка < 1 %). El_min = 10° (як у F8). Контрольний приклад: h = 420 км → ψ ≈ 12.48°, d ≈ 1390 км.

**Лист очікування (алгоритм).** У транзакції `SELECT … FROM events WHERE id = :id FOR UPDATE`; при скасуванні `registered` перший `waitlisted` за `created_at` стає `registered` + сповіщення. Інваріант: count(registered) ≤ capacity.

**Кеш прольотів.** grid_cell = (round(lat, 1), round(lon, 1)) як текст `"49.8:24.0"`. Перерахунок після кожного імпорту орбіт для клітинок з локаціями; для гостя — розрахунок на льоту з кешем на 6 год.

**Точність (перевіряється тестами проти Skyfield):** Az/El < 0.05°; схід/захід < 2 с; Сонце < 0.02°; освітленість збігається ≥ 99 % на 1000 випадкових моментах; F12 < 0.05°. Ці самі перевірки генерує `make accuracy` для сторінки «Точність».

---

## 6. База даних (PostgreSQL 16, 19 таблиць)

Розширення: `btree_gist`. Усі `timestamptz` у UTC. PK — `bigint identity`, якщо не сказано інакше.

1. **users** — id, email `citext` UNIQUE, password_hash, display_name, role `enum('observer','admin')` DEFAULT 'observer', is_blocked bool, created_at.
2. **locations** — id, user_id FK→users ON DELETE CASCADE, name, lat numeric(8,5) CHECK −90..90, lon numeric(8,5) CHECK −180..180, elevation_m int DEFAULT 0, bortle smallint CHECK 1..9, is_default bool, grid_cell text GENERATED.
3. **satellites** — norad_id int PK, name, intl_designator, std_magnitude numeric(4,2) NULL, std_mag_source text NULL, description text, is_featured bool.
4. **satellite_groups** — id, code UNIQUE, title, celestrak_group, refresh_hours smallint, is_active bool. Сід: `stations`, `visual`; `gnss`, `science` — міграцією даних у T43.
5. **satellite_group_members** — group_id FK, norad_id FK, PK(group_id, norad_id).
6. **orbital_elements** — id, norad_id FK, epoch timestamptz, mean_motion, eccentricity, inclination, raan, arg_perigee, mean_anomaly, bstar, raw_omm jsonb, fetched_at; UNIQUE(norad_id, epoch); INDEX(norad_id, epoch DESC).
7. **pass_predictions** — id, grid_cell, norad_id FK, elements_id FK, rise_at, culm_at, set_at, rise_az, set_az, max_el, vis_start_at, vis_end_at, min_magnitude NULL, computed_at; INDEX(grid_cell, rise_at).
8. **weather_forecasts** — grid_cell, forecast_at, cloud_total, cloud_low, cloud_mid, cloud_high, fetched_at; PK(grid_cell, forecast_at).
9. **model_settings** — key text PK, value numeric, description, updated_by FK NULL, updated_at.
10. **import_runs** — id, source, started_at, finished_at, status `enum('ok','error','skipped')`, records_in, records_upserted, http_status, error text.
11. **clubs** — id, name UNIQUE, city, description, created_by FK, created_at.
12. **club_members** — club_id FK, user_id FK, club_role `enum('member','organizer')`, status `enum('pending','approved','rejected')`, joined_at; PK(club_id, user_id).
13. **events** — id, club_id FK, title, description, starts_at, ends_at CHECK ends_at > starts_at, place_name, lat, lon, capacity int CHECK > 0, status `enum('planned','cancelled','finished')`, created_by FK.
14. **event_registrations** — id, event_id FK, user_id FK, status `enum('registered','waitlisted','cancelled','attended','no_show')`, created_at; UNIQUE(event_id, user_id).
15. **club_gear** — id, club_id FK, name, spec, is_active bool.
16. **gear_bookings** — id, gear_id FK, user_id FK, period tstzrange NOT NULL, status `enum('requested','confirmed','returned','cancelled')`, created_at;
    `EXCLUDE USING gist (gear_id WITH =, period WITH &&) WHERE (status IN ('requested','confirmed'))`.
17. **observations** — id, user_id FK, norad_id FK NULL, object_text NULL, observed_at, location_id FK NULL, rating smallint CHECK 1..5, notes, visibility `enum('private','public')`, moderation_status `enum('none','pending','approved','rejected')`, moderated_by FK NULL, moderated_at NULL, reject_reason NULL; CHECK (norad_id IS NOT NULL OR object_text IS NOT NULL).
18. **observation_photos** — id, observation_id FK ON DELETE CASCADE, file_path, mime, size_bytes, width, height.
19. **notifications** — id, user_id FK, type, title, body, link, read_at NULL, created_at; INDEX(user_id, read_at).

Не в БД: каталог зір і сузір'їв (статичний JSON), індекс ночі (рахується на льоту з `weather_forecasts`).

---

## 7. REST API (`/api/v1`)

Автентифікація: JWT у cookie `access_token` (httpOnly, Secure у production, SameSite=Lax, 7 діб). Помилки — `{"detail": "...", "code": "..."}`.

| Група | Ендпоінти |
|---|---|
| Службові | `GET /health` |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /me` |
| Каталог | `GET /satellites?group=&q=&page=`, `GET /satellites/{norad}`, `GET /elements/current?group=` (з `orbit_type`, `is_featured`) |
| Прольоти | `GET /passes?location_id=&days=7&max_mag=`, `GET /passes/point?lat=&lon=`, `GET /passes/{id}/track`, `GET /passes/{id}.ics` |
| Небо | `GET /sky/sun?at=` (підсонячна точка для глобуса), `GET /night-scores?location_id=&days=7` |
| Локації | CRUD `/me/locations` |
| Журнал | CRUD `/observations`, `POST /observations/{id}/photos`, `GET /observations/public` |
| Клуби | CRUD `/clubs`, `POST /clubs/{id}/join`, `PATCH /clubs/{id}/members/{user_id}` |
| Події | CRUD `/clubs/{id}/events`, `POST /events/{id}/register`, `DELETE /events/{id}/register`, `PATCH /events/{id}/attendance`, `GET /clubs/{id}/suggest-dates?from=&to=`, `GET /events/{id}.ics` |
| Оренда | CRUD `/clubs/{id}/gear`, `GET /gear/{id}/bookings?from=&to=`, `POST /gear/{id}/bookings`, `PATCH /bookings/{id}` |
| Сповіщення | `GET /notifications?unread=1`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all` |
| Модерація | `GET /moderation/queue`, `POST /moderation/observations/{id}` |
| Адмін | CRUD `/admin/users`, `/admin/satellites`, `/admin/groups`, `/admin/model-settings`; `GET /admin/imports`, `POST /admin/imports/{source}/run` |
| Звіти | `GET /reports/club/{id}.xlsx?month=YYYY-MM` |
| Довідка | `GET /meta/accuracy` |

---

## 8. Нефункціональні вимоги

- Бекенд — **один процес** Uvicorn (APScheduler живе всередині; кілька процесів = подвійний імпорт).
- Час — лише UTC у БД і API; на фронтенді показ у `Europe/Kyiv` через `Intl` (бібліотеки часових поясів не хардкодити).
- Паролі — argon2. Rate limit на `/auth/login` (5/хв на IP).
- Секрети лише в `.env` (не в репозиторії).
- Мова інтерфейсу — українська. Код, коментарі, коміти — англійською.
- Доступність: справжні `<button>`, `<a>`, `<label>`; контраст тексту ≥ 4.5:1; клавіатурна навігація.
- Глобус ≥ 30 FPS на Intel Mac з ~400 об'єктами.
