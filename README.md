# wx-service (weather assessment)

Production-quality Python distribution that ingests Corteva-style weather station files, computes yearly per-station statistics, and serves both datasets via a REST API.

## Requirements
- Windows + WSL2
- Docker Desktop with `docker compose`
- Python 3.11+
- `uv` (Astral) for environment + dependency management

## Quick note: `.venv` vs `.env`
- `.venv/` is the local Python virtual environment (packages live here).
- `.env` is for environment variables (DB URL, ports, credentials). It is loaded by Docker Compose and can be exported into your shell for CLI/Alembic.

## Data format (input)
- Directory: `data/wx_data/` (you provide)
- One `*.txt` file per station (`USC0010.txt` ⇒ `station_id=USC0010`)
- Rows: tab (or whitespace) separated columns:
	- `date` (YYYYMMDD)
	- `max_temp` (tenths °C)
	- `min_temp` (tenths °C)
	- `precip` (tenths mm)
- Missing values: `-9999` ⇒ stored as `NULL`

Unit conversions:
- temps: `raw_tenths_c / 10.0 = °C`
- precip: `raw_tenths_mm / 10.0 = mm`

## Local setup (WSL2-first)

### 0) Install `uv` and create the project environment

This repo uses `uv` to create and manage the project virtual environment at `.venv/` and to install all dependencies from `pyproject.toml`.

WSL2 install:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows install options:
- `winget install --id Astral.uv -e`
- or follow https://docs.astral.sh/uv/

Create/update the local venv and install dependencies:
```bash
# explicitly create `.venv/` (safe to run repeatedly)
uv venv .venv

# installs runtime deps into `.venv/`
uv sync

# install dev tools (pytest, ruff, black, pyright, etc.)
uv sync --extra dev
```

Run commands via `uv run` (no manual activation needed):
```bash
uv run python -c "import sys; print(sys.executable)"
```

### 1) Start Postgres via Docker Compose
```bash
cp .env.example .env

# Docker Compose auto-loads .env in this directory.
# For commands that read environment variables (Alembic/CLI), export it in your shell:
set -a; source .env; set +a

docker compose up -d db
docker compose ps
```

Confirm Postgres is healthy:
```bash
docker compose logs -f db
```

### 2) (Already done) Dependencies via `uv`
If you ran `uv sync` above, you’re ready to go.

### 3) Run migrations
Alembic reads `WX_DB_URL`.
```bash
set -a; source .env; set +a
uv run alembic upgrade head
```

### 4) Ingest weather files (idempotent)
```bash
set -a; source .env; set +a
uv run wx ingest --data-dir ./data/wx_data

# safe to re-run; duplicates are not created
uv run wx ingest --data-dir ./data/wx_data
```

### 5) Compute yearly stats (idempotent upsert)
```bash
set -a; source .env; set +a
uv run wx compute-stats
```

### 6) Run the API
```bash
set -a; source .env; set +a
uv run wx api --reload
```

- Swagger/OpenAPI UI: `http://localhost:8000/docs`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## API usage

Pagination is `limit` + `offset`.
- default `limit=100`
- max `limit=1000`

### `GET /api/weather`
Examples:
```bash
curl "http://localhost:8000/api/weather?limit=5&offset=0"
curl "http://localhost:8000/api/weather?station_id=USC0010&date_from=1985-01-01&date_to=1985-12-31&limit=5&offset=0"
```

### `GET /api/weather/stats`
Examples:
```bash
curl "http://localhost:8000/api/weather/stats?limit=5&offset=0"
curl "http://localhost:8000/api/weather/stats?station_id=USC0010&year_from=1985&year_to=1990&limit=5&offset=0"
```

## CLI
- `wx ingest --data-dir ./data/wx_data [--db-url ...] [--log-level ...] [--batch-size ...]`
- `wx compute-stats [--db-url ...] [--log-level ...]`
- `wx api [--db-url ...] [--log-level ...] [--host ...] [--port ...] [--reload]`

You can also run via module:
```bash
uv run python -m wx_service --help
uv run python -m wx_service api
```

## Tests

Unit tests (SQLite in-memory):
```bash
make test
```

Integration test (Postgres via compose):
```bash
set -a; source .env; set +a
docker compose up -d db
uv run pytest -m integration
```

## Quality tooling
```bash
make format
make lint
make typecheck
```

## Smoke scripts (outside-in)
These are bash scripts intended for WSL2.

```bash
chmod +x scripts/dev/wait_for_db.sh scripts/smoke/*.sh

set -a; source .env; set +a
scripts/smoke/test_api_health.sh
scripts/smoke/test_weather_query.sh
scripts/smoke/test_stats_query.sh
scripts/smoke/test_ingest_idempotent.sh
```

## Troubleshooting

- WSL2 + Docker Desktop context:
	- Ensure Docker Desktop is running.
	- From WSL2, `docker ps` should work.

- DB connection errors:
	- Verify `WX_DB_URL` is set: `echo $WX_DB_URL`
	- Verify Postgres health: `docker compose ps` and `docker compose logs db`
	- If port conflict on 5432, change `POSTGRES_PORT` in `.env`.

- API port conflict (8000):
	- Run `wx api --port 8001`.

## Key Completed Features
- [ ] `docker compose up -d db` works on WSL2
- [ ] `alembic upgrade head` applies cleanly on a fresh DB
- [ ] Ingestion is idempotent (`wx ingest` twice ⇒ same DB row count)
- [ ] `wx ingest`, `wx compute-stats`, and `wx api` run end-to-end
- [ ] `GET /api/weather` supports filters + pagination and returns JSON
- [ ] `GET /api/weather/stats` supports filters + pagination and returns JSON
- [ ] Swagger/OpenAPI available at `/docs`
- [ ] `make test` passes (unit tests)
- [ ] `make lint` / `make typecheck` run cleanly

---

## Manual Calculations Notebook

This repo includes a marimo notebook that can be set up independently to:
- Call the running API endpoints (`/api/weather` and `/api/weather/stats`)
- Compute the same station-year statistics directly from the database using raw SQL
- Compare API results vs manual SQL results

Notebook file: `notebooks/manual_calculations.py`

### 1) Install notebook dependencies (via `uv`)
Marimo is provided as an optional dependency extra.
```bash
uv sync --extra notebook
```

### 2) Ensure your environment variables are set (`.env`)
Global/runtime environment variables go in `.env` (not `.venv`).

```bash
cp .env.example .env

# If you edited `.env` in Windows, it may have CRLF line endings.
# From WSL2, normalize to LF (safe to run even if already LF):
sed -i 's/\r$//' .env

# Export variables into your current WSL2 shell session:
set -a; source .env; set +a
```

### (Windows + WSL2) Docker Desktop setup (if running docker from WSL)
Enable WSL engine + integration in Docker Desktop:

On Windows, open Docker Desktop:
- Settings → General: ensure **Use the WSL 2 based engine** is enabled (wording may vary slightly).
- Settings → Resources → WSL Integration:
	- Enable integration for your distro (e.g., Ubuntu)
	- Click **Apply & Restart**

After restarting, verify from inside your WSL distro:
```bash
docker ps
docker compose version
```

### 3) Ensure the database is populated
```bash
docker compose up -d db
uv run alembic upgrade head
uv run wx ingest --data-dir ./data/wx_data
uv run wx compute-stats
```

### 4) Start the API (so the notebook can call endpoints)
```bash
uv run wx api --reload
```

### 5) Run the marimo notebook
```bash
uv run marimo edit notebooks/manual_calculations.py
```

The notebook computes, for every year and station:
- Average maximum temperature (°C)
- Average minimum temperature (°C)
- Total accumulated precipitation (cm)

Missing values are ignored in the aggregates.

### Schema + variable naming (used by the notebook)
- `weather_observation.obs_date` is a SQL `date` (ingested from YYYYMMDD)
- `weather_observation.max_temp_c` / `min_temp_c` are in °C (`raw_tenths_c / 10.0`)
- `weather_observation.precip_mm` is in mm (`raw_tenths_mm / 10.0`)
- Manual precip conversion: `total_precip_cm = sum(precip_mm) / 10.0`

### Notes on correctness
- The stats logic is implemented in SQL in the service layer and uses SQL aggregates (`AVG`, `SUM`) which ignore NULLs by default.
- The notebook queries the *same database* as the API via `WX_DB_URL`; if you see mismatches, the notebook output includes hints (e.g., run `wx compute-stats`, verify `WX_DB_URL`).
