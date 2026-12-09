# НадНебо

Вебсистема відстеження штучних супутників Землі та планування астрономічних спостережень. Курсова робота з дисципліни «Вебтехнології та розробка вебзастосувань».

> Проєкт у розробці. Інструкція з повного запуску з'явиться в задачі T36.

## Документація
- [Специфікація](docs/SPEC.md) · [Дизайн-система](docs/DESIGN.md) · [План](docs/PLAN.md) · [Прогрес](docs/PROGRESS.md)

## Швидкий старт (розробка)
```bash
cp .env.example .env      # заповнити значення
make up                   # PostgreSQL + бекенд у Docker
make migrate
make fe-install && make fe-dev
```

## Атрибуції
Orbital data: CelesTrak · Weather: Open-Meteo.com (CC BY 4.0) · Earth imagery: NASA Earth Observatory · Star data: HYG Database (CC BY-SA 4.0) · Constellations: d3-celestial (BSD-3-Clause).

Каталог неба у `frontend/public/data/` згенеровано командою `make sky-data` (джерела закріплені на конкретних комітах):
- `stars.json` — похідний від [HYG Database v4.1](https://github.com/astronexus/HYG-Database) © David Nash, поширюється за ліцензією CC BY-SA 4.0;
- `constellations.json` — лінії сузір'їв з [d3-celestial](https://github.com/ofrohn/d3-celestial) © Olaf Frohn, BSD-3-Clause.

Текстури Землі у `frontend/public/textures/` (4096×2048) згенеровано командою `make textures`, зображення — NASA Earth Observatory:
- `earth-day.jpg` — Blue Marble: Next Generation з рельєфом і батиметрією, грудень 2004 (Reto Stöckli, NASA Earth Observatory);
- `earth-night.jpg` — Black Marble 2016 (Joshua Stevens, NASA Earth Observatory, дані Suomi NPP VIIRS).
