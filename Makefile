.PHONY: help venv install format lint typecheck test db-up db-down migrate api ingest compute-stats

PYTHON ?= python

help:
	@echo "Targets: venv install format lint typecheck test db-up db-down migrate api ingest compute-stats"

venv:
	$(PYTHON) -m venv .venv

install:
	$(PYTHON) -m pip install -U pip
	$(PYTHON) -m pip install -e ".[dev]"

format:
	$(PYTHON) -m black .
	$(PYTHON) -m ruff format .

lint:
	$(PYTHON) -m ruff check .

typecheck:
	pyright

test:
	$(PYTHON) -m pytest

db-up:
	docker compose up -d db

db-down:
	docker compose down

migrate:
	alembic upgrade head

api:
	wx api

ingest:
	wx ingest --data-dir ./wx_data

compute-stats:
	wx compute-stats
