.PHONY: help venv install format lint typecheck test \
	compose-up compose-down compose-reset compose-build-nocache ps logs \
	migrate ingest compute-stats \
	ingest-debug ingest-debug-logs db-count db-activity \
	check-eol fix-eol

UV ?= uv

# Helps avoid confusing hardlink warnings on /mnt/c.
export UV_LINK_MODE ?= copy

UV_RUN := $(UV) run
UV_RUN_ENV := $(UV) run --env-file .env

help:
	@echo "Targets: venv install format lint typecheck test"
	@echo "         compose-up compose-down compose-reset compose-build-nocache ps logs"
	@echo "         migrate ingest compute-stats"
	@echo "         ingest-debug ingest-debug-logs db-count db-activity"
	@echo "         check-eol fix-eol"

venv:
	$(UV) venv .venv

install:
	$(UV) sync --extra dev

format:
	$(UV_RUN) black .
	$(UV_RUN) ruff format .

lint:
	$(UV_RUN) ruff check .

typecheck:
	$(UV_RUN) pyright

test:
	$(UV_RUN) pytest

compose-up:
	docker compose up -d db api

compose-down:
	docker compose down

compose-reset:
	docker compose down -v

compose-build-nocache:
	docker compose build --no-cache migrate ingest compute-stats api

ps:
	docker compose ps

logs:
	docker compose logs -f --tail=200

migrate:
	docker compose run --rm migrate

ingest:
	docker compose run --rm ingest

check-eol:
	@bash scripts/dev/check_crlf.sh

fix-eol:
	@bash scripts/dev/fix_crlf.sh

compute-stats:
	docker compose run --rm compute-stats

# Debug-friendly ingest run (keeps container so logs can be tailed)
ingest-debug:
	-docker rm -f wx-ingest-debug
	docker compose run --name wx-ingest-debug ingest

ingest-debug-logs:
	docker logs -f wx-ingest-debug

db-count:
	docker compose exec -T db psql -U wx -d wx -c "select count(*) from weather_observation;"

db-activity:
	docker compose exec -T db psql -U wx -d wx -c "select pid, state, wait_event_type, wait_event, now()-xact_start as xact_age, now()-query_start as query_age, left(query,120) as query from pg_stat_activity where datname='wx' order by pid;"
