.PHONY: help venv install format lint typecheck test db-up db-down migrate api ingest compute-stats

UV ?= uv

help:
	@echo "Targets: venv install format lint typecheck test db-up db-down migrate api ingest compute-stats"

venv:
	$(UV) venv .venv

install:
	$(UV) sync --extra dev

format:
	$(UV) run black .
	$(UV) run ruff format .

lint:
	$(UV) run ruff check .

typecheck:
	$(UV) run pyright

test:
	$(UV) run pytest

db-up:
	docker compose up -d db

db-down:
	docker compose down

migrate:
	$(UV) run alembic upgrade head

api:
	$(UV) run wx api

ingest:
	$(UV) run wx ingest --data-dir ./data/wx_data

compute-stats:
	$(UV) run wx compute-stats
