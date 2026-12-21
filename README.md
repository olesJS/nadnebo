# NadNebo

A web app that tracks Earth satellites and helps you plan sky observations.

Coursework for Web Technologies and Web Application Development, Lviv Polytechnic National University.

![Globe with satellites, the ISS selected with its ground track and visibility zone](assets/readme/home.jpg)

## Features

- 3D globe with live satellite positions from CelesTrak orbits, a time slider and a day/night line.
- Visible passes over any point, with a sky map that shows the path against the stars.
- Night quality score for a saved location, based on clouds, the Moon and light pollution.
- Astronomy clubs with members, events and a waiting list.
- Club equipment rental: the database itself blocks bookings that overlap.
- Observation journal with photos, public entries and moderation.
- Admin panel for the satellite catalog and imports, plus a monthly club report in XLSX.
- Accuracy page that compares our own orbit and sky math with Skyfield.

![Pass table and sky map with the path of one pass](assets/readme/passes.jpg)

## Tech stack

| Part | Tools |
|---|---|
| Frontend | React, TypeScript, Vite, react-globe.gl, satellite.js, TanStack Query |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, APScheduler, sgp4 |
| Database | PostgreSQL 16 with btree_gist |
| Testing | pytest with Skyfield reference values, tsc and ESLint, Playwright |
| Infrastructure | Docker Compose, uv, make |

## Getting started

You need:

- Docker Desktop
- Node 24
- make

Clone the repo and create your config:

```bash
git clone https://github.com/olesJS/nadnebo.git && cd nadnebo
cp .env.example .env
```

In `.env`, set at least `POSTGRES_PASSWORD` (the same one in `DATABASE_URL`), `JWT_SECRET`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`. You can also set `DEMO_PASSWORD` for the demo accounts. If you leave it empty, `make seed` prints a generated one.

Then run these commands in this order:

```bash
make migrate      # database schema
make up           # database and API
make import       # orbits and weather
make ephemeris    # Moon data
make seed         # demo data
make fe-install   # frontend packages
make fe-dev       # frontend server
```

Open http://localhost:5173. The API runs at http://localhost:8000.

Run `make migrate` before `make up`. The import scheduler reads satellite groups from the database when the backend starts. If the backend started on an empty database, restart it after the migration: `docker compose restart backend`.

## Public demo

`make prod-up` builds the frontend and starts it with the API behind Caddy at http://localhost:8080. It replaces the dev backend, so only one backend runs. `make tunnel` opens a public HTTPS link (`https://….trycloudflare.com`) through a Cloudflare Quick Tunnel, with no account needed. The link changes on every run. `make prod-up` refuses to start while `JWT_SECRET` or any of the passwords in `.env` is empty or still the example value. After you change the passwords, run `make reset-passwords`. Run `make prod-down` before you go back to `make up`.

## Useful commands

| Command | What it does |
|---|---|
| `make check` | Lint, backend tests and frontend checks |
| `make test` | Backend tests; one file: `make test t=tests/astro/test_passes.py` |
| `make e2e` | Browser tests in Chrome; the servers must be running |
| `make accuracy` | Rebuilds the data for the accuracy page |
| `make logs` | Shows Docker logs |
| `make down` | Stops the containers; the data stays |
| `make prod-up` / `make prod-down` | Starts / stops the production stack on port 8080 |
| `make tunnel` | Public HTTPS link to the production stack |
| `make reset-passwords` | Sets the admin and demo passwords from `.env` |

## Data sources and credits

- Orbital data: [CelesTrak](https://celestrak.org).
- Weather: [Open-Meteo](https://open-meteo.com) (CC BY 4.0).
- Earth textures: NASA Earth Observatory, Blue Marble and Black Marble.
- Star catalog: [HYG Database](https://github.com/astronexus/HYG-Database) by David Nash (CC BY-SA 4.0).
- Constellation lines: [d3-celestial](https://github.com/ofrohn/d3-celestial) by Olaf Frohn (BSD-3-Clause).
- Moon position: JPL DE421 ephemeris.
