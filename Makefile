.PHONY: up down logs migrate revision test lint import seed fe-install fe-dev fe-check check sky-data deploy

DC := docker compose
BE := $(DC) run --rm backend

up:
	$(DC) up -d --build

down:
	$(DC) down

logs:
	$(DC) logs -f --tail=200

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

seed:
	$(BE) python -m app.seed

# One-time: HYG stars and d3-celestial lines -> frontend/public/data/ (SPEC §4)
sky-data:
	$(DC) run --rm -v $(CURDIR)/scripts:/scripts:ro -v $(CURDIR)/frontend/public/data:/out backend python /scripts/build_sky_data.py /out

fe-install:
	cd frontend && npm install

fe-dev:
	cd frontend && npm run dev

fe-check:
	cd frontend && npm run typecheck && npm run lint

check: lint test fe-check

deploy:
	@echo "Deploy is optional (PLAN.md, module 12). See README once T37 is done."
