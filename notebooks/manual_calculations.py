import os
from datetime import date

import httpx
import marimo as mo
from sqlalchemy import create_engine, text

app = mo.App(width="medium")


@app.cell
def _():
    """Configuration.

    This notebook uses:
    - `.venv/` for Python packages (managed by uv)
    - `.env` for environment variables (e.g. WX_DB_URL)

    To run (from repo root):
      uv sync --extra notebook
            uv run --env-file .env marimo edit notebooks/manual_calculations.py

    The API must be running for endpoint comparisons:
            docker compose up -d api
    """

    wx_db_url = os.environ.get("WX_DB_URL")
    api_base_url = os.environ.get("WX_API_BASE_URL", "http://localhost:8000")

    if not wx_db_url:
        raise RuntimeError(
            "WX_DB_URL is not set. Create .env from .env.example and run this notebook via: uv run --env-file .env ..."
        )

    engine = create_engine(wx_db_url, pool_pre_ping=True)

    return api_base_url, engine


@app.cell
def _(mo):
    mo.md(
        r"""
# Manual calculations notebook

This notebook validates that:

1) The database contains the ingested raw weather observations.
2) The manual SQL aggregations match the intended stats logic.
3) The `/api/weather/stats` endpoint returns values consistent with the database.

---

## Schema (what the API/SQL operate on)

### Table: `weather_observation`
- `station_id` (text)
- `obs_date` (date)
- `max_temp_c` (float, °C, nullable)
- `min_temp_c` (float, °C, nullable)
- `precip_mm` (float, mm, nullable)

Notes:
- Missing input `-9999` is stored as `NULL`.
- Units are normalized at ingest time:
  - temps: `raw_tenths_c / 10.0 = °C`
  - precip: `raw_tenths_mm / 10.0 = mm`

### Yearly stats definition
For every `station_id` and `year` (derived from `obs_date`):
- Average maximum temperature (°C), ignoring NULLs
- Average minimum temperature (°C), ignoring NULLs
- Total precipitation (cm)
  - computed from stored `precip_mm` as: `sum(precip_mm) / 10.0`
  - if all precip values are NULL for that station-year, the total is NULL
"""
    )


@app.cell
def _(engine, mo):
    """Sanity checks that the DB contains ingested data."""

    with engine.connect() as conn:
        counts = conn.execute(
            text(
                """
                SELECT
                  (SELECT COUNT(*) FROM weather_observation) AS observation_rows,
                  (SELECT COUNT(*) FROM weather_yearly_stats) AS stats_rows
                """
            )
        ).mappings().one()

        date_range = conn.execute(
            text(
                """
                SELECT
                  MIN(obs_date) AS min_date,
                  MAX(obs_date) AS max_date,
                  COUNT(DISTINCT station_id) AS station_count
                FROM weather_observation
                """
            )
        ).mappings().one()

        # Postgres-only duplicate check (composite distinct)
        dup_check = None
        try:
            dup_check = conn.execute(
                text(
                    """
                    SELECT
                      COUNT(*) - COUNT(DISTINCT (station_id, obs_date)) AS duplicate_rows
                    FROM weather_observation
                    """
                )
            ).scalar_one()
        except Exception:
            dup_check = "(duplicate check not supported on this dialect)"

    mo.md(
        f"""
## Database sanity

- `weather_observation` rows: **{counts['observation_rows']}**
- `weather_yearly_stats` rows: **{counts['stats_rows']}**
- stations: **{date_range['station_count']}**
- date range: **{date_range['min_date']}** → **{date_range['max_date']}**
- duplicate `(station_id, obs_date)` rows: **{dup_check}**
"""
    )


@app.cell
def _(engine):
    """Manual SQL aggregation: average temperatures (°C), ignoring NULLs."""

    with engine.connect() as conn:
        temp_rows = conn.execute(
            text(
                """
                SELECT
                  station_id,
                  EXTRACT(YEAR FROM obs_date)::int AS year,
                  AVG(max_temp_c) AS avg_max_temp_c,
                  AVG(min_temp_c) AS avg_min_temp_c
                FROM weather_observation
                GROUP BY station_id, EXTRACT(YEAR FROM obs_date)
                ORDER BY station_id, year
                """
            )
        ).mappings().all()

    return temp_rows


@app.cell
def _(engine):
    """Manual SQL aggregation: total precipitation (cm), ignoring NULLs."""

    with engine.connect() as conn:
        precip_rows = conn.execute(
            text(
                """
                SELECT
                  station_id,
                  EXTRACT(YEAR FROM obs_date)::int AS year,
                  (SUM(precip_mm) / 10.0) AS total_precip_cm
                FROM weather_observation
                GROUP BY station_id, EXTRACT(YEAR FROM obs_date)
                ORDER BY station_id, year
                """
            )
        ).mappings().all()

    return precip_rows


@app.cell
def _(mo, precip_rows, temp_rows):
    """Join manual aggregates into the target schema shape."""

    key = lambda r: (r["station_id"], int(r["year"]))

    temps = {key(r): dict(r) for r in temp_rows}
    precs = {key(r): dict(r) for r in precip_rows}

    all_keys = sorted(set(temps) | set(precs))
    manual = []
    for k in all_keys:
        station_id, year = k
        row = {
            "station_id": station_id,
            "year": year,
            "avg_max_temp_c": temps.get(k, {}).get("avg_max_temp_c"),
            "avg_min_temp_c": temps.get(k, {}).get("avg_min_temp_c"),
            "total_precip_cm": precs.get(k, {}).get("total_precip_cm"),
        }
        manual.append(row)

    mo.md(f"## Manual stats rows computed: **{len(manual)}**")
    mo.ui.table(manual[:25])

    return manual


@app.cell
def _(api_base_url, manual, mo):
    """Fetch `/api/weather/stats` and compare to manual SQL results.

    Requires the API to be running at `api_base_url`.
    """

    def fetch_all_stats() -> list[dict]:
        items: list[dict] = []
        limit = 1000
        offset = 0
        with httpx.Client(base_url=api_base_url, timeout=30.0) as client:
            while True:
                resp = client.get(
                    "/api/weather/stats",
                    params={"limit": limit, "offset": offset},
                )
                resp.raise_for_status()
                body = resp.json()
                page_items = body.get("items", [])
                items.extend(page_items)
                if len(page_items) < limit:
                    break
                offset += limit
        return items

    api_items = fetch_all_stats()

    def key(r: dict) -> tuple[str, int]:
        return (r["station_id"], int(r["year"]))

    manual_map = {key(r): r for r in manual}
    api_map = {key(r): r for r in api_items}

    all_keys = sorted(set(manual_map) | set(api_map))

    def _close(a, b, eps=1e-9):
        if a is None and b is None:
            return True
        if a is None or b is None:
            return False
        return abs(float(a) - float(b)) <= eps

    mismatches = []
    for k in all_keys:
        m = manual_map.get(k)
        a = api_map.get(k)
        if m is None or a is None:
            mismatches.append({"key": k, "manual": m, "api": a})
            continue

        if not (
            _close(m.get("avg_max_temp_c"), a.get("avg_max_temp_c"))
            and _close(m.get("avg_min_temp_c"), a.get("avg_min_temp_c"))
            and _close(m.get("total_precip_cm"), a.get("total_precip_cm"))
        ):
            mismatches.append({"key": k, "manual": m, "api": a})

    mo.md(
        f"""
## API comparison

- API base URL: `{api_base_url}`
- API stats rows fetched: **{len(api_items)}**
- Manual stats rows: **{len(manual)}**
- Mismatches: **{len(mismatches)}**

If mismatches is non-zero, verify you ran `wx compute-stats` and that the API points at the same database (`WX_DB_URL`).
"""
    )

    if mismatches:
        mo.ui.table(mismatches[:25])

    return api_items, mismatches


if __name__ == "__main__":
    app.run()
