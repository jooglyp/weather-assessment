# wx-service (weather assessment)

Production-quality Python distribution that ingests Corteva-style weather station files, computes yearly per-station statistics, and serves both datasets via a REST API.

## Requirements
- Windows + WSL2
- Docker Desktop with `docker compose`
- Python 3.11+

## Data format (input)
- Directory: `wx_data/` (you provide)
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

### 1) Start Postgres via Docker Compose
```bash
cp .env.example .env

# load env vars into your WSL shell
set -a; source .env; set +a

docker compose up -d db
docker compose ps
```

Confirm Postgres is healthy:
```bash
docker compose logs -f db
```

### 2) Create a virtualenv and install
```bash
python -m venv .venv
source .venv/bin/activate

python -m pip install -U pip
python -m pip install -e ".[dev]"
```

### 3) Run migrations
Alembic reads `WX_DB_URL`.
```bash
set -a; source .env; set +a
alembic upgrade head
```

### 4) Ingest weather files (idempotent)
```bash
set -a; source .env; set +a
wx ingest --data-dir ./wx_data

# safe to re-run; duplicates are not created
wx ingest --data-dir ./wx_data
```

### 5) Compute yearly stats (idempotent upsert)
```bash
set -a; source .env; set +a
wx compute-stats
```

### 6) Run the API
```bash
set -a; source .env; set +a
wx api --reload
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
- `wx ingest --data-dir ./wx_data [--db-url ...] [--log-level ...] [--batch-size ...]`
- `wx compute-stats [--db-url ...] [--log-level ...]`
- `wx api [--db-url ...] [--log-level ...] [--host ...] [--port ...] [--reload]`

You can also run via module:
```bash
python -m wx_service --help
python -m wx_service api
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
pytest -m integration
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

## Definition of Done (checklist)
- [ ] `docker compose up -d db` works on WSL2
- [ ] `alembic upgrade head` applies cleanly on a fresh DB
- [ ] Ingestion is idempotent (`wx ingest` twice ⇒ same DB row count)
- [ ] `wx ingest`, `wx compute-stats`, and `wx api` run end-to-end
- [ ] `GET /api/weather` supports filters + pagination and returns JSON
- [ ] `GET /api/weather/stats` supports filters + pagination and returns JSON
- [ ] Swagger/OpenAPI available at `/docs`
- [ ] `make test` passes (unit tests)
- [ ] `make lint` / `make typecheck` run cleanly
