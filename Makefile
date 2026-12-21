.PHONY: up down logs prod-up prod-down prod-logs tunnel migrate revision test lint import seed ephemeris fe-install fe-dev fe-check e2e check sky-data textures accuracy deploy

DC := docker compose
BE := $(DC) run --rm backend

up:
	$(DC) up -d --build

down:
	$(DC) down

logs:
	$(DC) logs -f --tail=200

# Local production stack for the public demo (README, "Public demo"): Caddy on localhost:8080
# serves the built frontend and proxies /api. Same Compose project and service name as dev, so
# prod-up replaces the dev backend instead of starting a second one (one scheduler only).
PROD := $(DC) -f docker-compose.yml -f docker-compose.prod.yml

prod-up:
	@secret="$$(grep -E '^JWT_SECRET=' .env | cut -d= -f2-)"; \
	case "$$secret" in ""|generate-with-*|dev-insecure-secret) \
	  echo "JWT_SECRET in .env is a placeholder; set it first: openssl rand -hex 32"; exit 1;; esac
	@if [ -n "$$($(DC) ps -q backend)" ]; then \
	  echo "A backend is running: replacing it with the production one (only one may run)."; fi
	$(PROD) up -d --build
	@echo "Open http://localhost:8080 ; public URL: make tunnel"

# No -v: the pgdata and media volumes are shared with dev and must survive.
prod-down:
	$(PROD) down

prod-logs:
	$(PROD) logs -f --tail=200

tunnel:
	@scripts/tunnel.sh

migrate:
	$(BE) alembic upgrade head

revision:
	$(BE) alembic revision --autogenerate -m "$(m)"

# make test            -> all backend tests
# make test t=tests/astro/test_passes.py
test:
	$(BE) pytest -q $(t)

lint:
	$(BE) ruff check .
	$(BE) ruff format --check .

import:
	$(BE) python -m app.ingest.run celestrak
	$(BE) python -m app.ingest.run open-meteo

seed:
	$(BE) python -m app.seed

# One-time: JPL DE421 (~17 MB) for the Moon in the night index -> backend/data/ephemeris/
ephemeris:
	$(BE) python -c "from app.services.night import ephemeris; ephemeris()"

# Regenerate backend/app/data/accuracy.json: our math vs Skyfield (SPEC §5; needs `make ephemeris`)
accuracy:
	$(BE) python -m scripts.accuracy

# One-time: HYG stars and d3-celestial lines -> frontend/public/data/ (SPEC §4)
sky-data:
	$(DC) run --rm -v $(CURDIR)/scripts:/scripts:ro -v $(CURDIR)/frontend/public/data:/out backend python /scripts/build_sky_data.py /out

# One-time: NASA Blue Marble / Black Marble -> frontend/public/textures/ (SPEC §4)
textures:
	$(DC) run --rm -v $(CURDIR)/scripts:/scripts:ro -v $(CURDIR)/frontend/public/textures:/out backend uv run --frozen --with pillow python /scripts/fetch_textures.py /out

fe-install:
	cd frontend && npm install

fe-dev:
	cd frontend && npm run dev

fe-check:
	cd frontend && npm run typecheck && npm run lint && npm test

check: lint test fe-check

# End-to-end scenarios (frontend/e2e, Playwright + installed Google Chrome) against running
# servers: `make up` and `make fe-dev` first. Not part of `make check`. Reads .env for the
# database name: test accounts are promoted and deleted through psql in the db container.
E2E_BASE_URL ?= http://localhost:5173
e2e:
	@curl -sf -o /dev/null http://localhost:8000/api/v1/health || { echo "Backend is not running: make up"; exit 1; }
	@curl -sf -o /dev/null $(E2E_BASE_URL) || { echo "Frontend is not running at $(E2E_BASE_URL): make fe-dev"; exit 1; }
	cd frontend && set -a && . ../.env && set +a && E2E_BASE_URL=$(E2E_BASE_URL) npm run e2e

deploy:
	@echo "Deploy is optional (PLAN.md, module 12). See README once T37 is done."
