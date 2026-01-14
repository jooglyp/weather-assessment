# wx-service (weather assessment)

Production-quality Python distribution that ingests Corteva-style weather station files, computes yearly per-station statistics, and serves both datasets via a REST API.

## Requirements
- Windows + WSL2
- Docker Desktop with `docker compose`
- Python 3.11+
- `uv` (Astral) for environment + dependency management

## Quick note: `.venv` vs `.env`
- `.venv/` is the local Python virtual environment (packages live here).
- `.env` is the single runtime configuration source. Docker Compose services and one-off jobs load it via `env_file: .env`.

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

## Local setup (WSL2-first, container-first)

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

If working from `/mnt/c`, `uv` may warn about hardlinks. Prefer:
```bash
export UV_LINK_MODE=copy
```

### (Windows + WSL2) Docker Desktop setup (if running docker from WSL)
Enable WSL engine + integration in Docker Desktop:

On Windows, open Docker Desktop:
- Settings → General: ensure **Use the WSL 2 based engine** is enabled (wording may vary slightly).
- Settings → Resources → WSL Integration:
		- Enable integration for the WSL distro (e.g., Ubuntu)
	- Click **Apply & Restart**

After restarting, verify from inside the WSL distro:
```bash
docker ps
docker compose version
```

### 1) Configure environment
```bash
cp .env.example .env

# If you edited `.env` in Windows, it may have CRLF line endings.
# From WSL2, normalize to LF (safe to run even if already LF):
sed -i 's/\r$//' .env
```

Compose and `uv` do not automatically share environment state:
- Docker Compose loads `.env` for service config.
- Host `uv` commands must use `uv run --env-file .env ...` (or set `UV_ENV_FILE=.env`).

### 2) Start services (DB + API) in Docker Compose
```bash
docker compose up -d db api
docker compose ps
```

If you are starting from a clean reset (`docker compose down -v`), run the full workflow in this exact order:
```bash
docker compose up -d db api
docker compose run --rm migrate
docker compose run --rm ingest
docker compose run --rm compute-stats
```

If you see `password authentication failed for user "wx"` when running migrations, it usually means one of these is true:
- You have an existing Postgres already bound to port `5432` (not the Compose container).
- The Compose Postgres volume already exists with different credentials (changing `POSTGRES_PASSWORD` later does not reset the DB user password).

Helpful checks:
```bash
docker compose ps
docker compose port db 5432
docker compose logs --tail 200 db
```

Fix option A (recommended for local dev): reset the Compose database volume (DESTROYS local DB data):
```bash
docker compose down -v
docker compose up -d db
```

Fix option B: reset the password inside the container (keeps data):
```bash
# Example values from .env.example
docker compose exec -T db psql -U wx -d wx -c "ALTER USER wx WITH PASSWORD 'wx';"
```

If port `5432` is already taken on the host machine, change `POSTGRES_PORT` in `.env` (e.g. `5433`).

### 3) Run migrations (one-off container job)

If you see `env: 'bash\r': No such file or directory`, see the [CRLF Line Endings](#crlf-line-endings-wsl2windows) troubleshooting section below for the fix and rebuild instructions.

```bash
docker compose run --rm migrate
```

### 4) Ingest weather files (one-off container job, idempotent)
```bash
docker compose run --rm ingest
```

Re-run `docker compose run --rm ingest` to confirm idempotency.

### 5) Compute yearly stats (one-off container job, idempotent upsert)
```bash
docker compose run --rm compute-stats
```

- Swagger/OpenAPI UI: `http://localhost:8000/docs`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

Validate from inside the Compose network (avoids WSL2 NAT vs mirrored-mode ambiguity):
```bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"
```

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
docker compose up -d db
uv run --env-file .env pytest -m integration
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
scripts/smoke/test_api_health.sh
scripts/smoke/test_weather_query.sh
scripts/smoke/test_stats_query.sh
WX_DB_URL=unused scripts/smoke/test_ingest_idempotent.sh
```

## Troubleshooting

- WSL2 + Docker Desktop context:
	- Ensure Docker Desktop is running.
	- From WSL2, `docker ps` should work.

- DB connection errors:
	- Verify Postgres health: `docker compose ps` and `docker compose logs db`
	- If port conflict on 5432, change `POSTGRES_PORT` in `.env`.

- API port conflict (8000):
	- Change `WX_API_PORT` in `.env` (e.g. `8001`) and re-run `docker compose up -d`.

- `password authentication failed for user "wx"`:
	- Changing `POSTGRES_*` after the Postgres volume is created does not change existing DB credentials.
	- Reset local DB data (destructive): `make compose-reset` then `make compose-up`.
	- Or change the password inside the container: `docker compose exec -T db psql -U wx -d wx -c "ALTER USER wx WITH PASSWORD 'wx';"`

- `uv` cannot see env vars:
	- Use `uv run --env-file .env ...` or set `UV_ENV_FILE=.env`.

- WSL2 networking confusion:
	- Service-to-service traffic is always via Docker DNS (`db` hostname inside Compose).
	- For validation from WSL, prefer `docker compose exec ...` checks over `curl localhost:...` when in doubt.

- Ingest appears to hang / no rows visible:
   - `docker compose run --rm ingest` runs as a one-off container; `docker compose logs -f ingest` may show nothing.
   - Find and tail the one-off container logs:
      - `docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}' | grep ingest-run`
      - `docker logs -f <container_id>`
   - Confirm rows are being committed while ingest runs:
      - `docker compose exec -T db psql -U wx -d wx -c "select count(*) from weather_observation;"`
      - `docker compose exec -T db psql -U wx -d wx -c "select pid, state, wait_event_type, wait_event, left(query,120) as query from pg_stat_activity where datname='wx' order by pid;"`
   - Debug mode (keeps a stable container name):
      - `make ingest-debug` then `make ingest-debug-logs`

### CRLF Line Endings (WSL2/Windows)

**Symptom:** `env: 'bash\r': No such file or directory` when running `docker compose run --rm migrate` (or other job containers).

**Root cause:** Shell scripts with Windows CRLF line endings (`\r\n`) were copied into the Docker image. Linux interprets the shebang as `#!/usr/bin/env bash\r`, which is not a valid interpreter path.

**Why fixing the host file isn't enough:** Docker layer caching means the broken script is already baked into the image. Fixing the working tree doesn't update the container until you rebuild.

**Complete fix (from WSL2):**

1. **Check for CRLF in tracked files:**
   ```bash
   make check-eol
   ```

2. **Fix all CRLF → LF in the working tree:**
   ```bash
   make fix-eol
   ```

3. **Apply git normalization (enforces `.gitattributes`):**
   ```bash
   git add --renormalize .
   ```

4. **Rebuild Docker images without cache:**
   Preferred (rebuilds all repo services):
   ```bash
   make compose-build-nocache
   ```
   Or for a specific service:
   ```bash
   docker compose build --no-cache migrate
   ```

5. **Verify the fix:**
   ```bash
   docker compose run --rm migrate
   ```

**Prevention:**
- `.gitattributes` enforces LF for shell scripts, Dockerfiles, and other Linux-sensitive files (already in this repo).
- `.editorconfig` configures editors to use LF automatically (already in this repo).
- Run `make check-eol` before committing changes to catch issues early.

<!-- =============================== USE CASE: MANUAL CALCULATIONS NOTEBOOK (INTENTIONALLY REDUNDANT) =============================== -->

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

### 2) Ensure environment variables are set (`.env`)
Global/runtime environment variables go in `.env` (not `.venv`).

```bash
cp .env.example .env

# If you edited `.env` in Windows, it may have CRLF line endings.
# From WSL2, normalize to LF (safe to run even if already LF):
sed -i 's/\r$//' .env
```

### 3) Ensure the database is populated
```bash
docker compose up -d db api
docker compose run --rm migrate
docker compose run --rm ingest
docker compose run --rm compute-stats
```

### 4) Run the marimo notebook
```bash
uv run --env-file .env marimo edit notebooks/manual_calculations.py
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
