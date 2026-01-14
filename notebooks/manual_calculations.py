import marimo

__generated_with = "0.19.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import os
    return (os,)


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _():
    import httpx
    return (httpx,)


@app.cell
def _():
    from sqlalchemy import create_engine, text
    return create_engine, text


@app.cell
def _(create_engine, os):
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
    from wx_service.diag.db import mask_db_url

    wx_db_url_masked = mask_db_url(wx_db_url)
    return api_base_url, engine, wx_db_url_masked


@app.cell
def _(api_base_url, engine, mo, wx_db_url_masked):
    """Fail-fast: prove which DB instance marimo is connected to."""

    from wx_service.diag.db import get_db_identity

    ident = get_db_identity(engine=engine)

    mo.md(
        f"""
    ## Connection diagnostics (marimo)

    - `WX_DB_URL` (masked): `{wx_db_url_masked}`
    - `WX_API_BASE_URL`: `{api_base_url}`
    - server: `{ident.inet_server_addr}:{ident.inet_server_port}`
    - db/user: `{ident.current_database}` / `{ident.current_user}`
    - postmaster start: `{ident.postmaster_start_time}`
    - fingerprint: `{ident.fingerprint}`
    """
    )
    return


@app.cell
def _(mo):
    """Explicitly map the exercise requirement to the repo artifacts."""

    def _assignment_view():
        return mo.md(
            r"""
## Assignment: database choice + data model

- Database used for this exercise: **Postgres** (Docker Compose `db`)
- ORM model definition (SQLAlchemy): `src/wx_service/db/models.py`
- Schema / DDL-equivalent definition (Alembic migration): `alembic/versions/20260112_0001_initial.py`
"""
        )

    mo.output.replace(_assignment_view())
    return


@app.cell
def _(mo):
    mo.md(r"""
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
    """)
    return


@app.cell
def _(engine, mo, text):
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
    return


@app.cell
def _(engine, text):
    """Manual SQL aggregation: average temperatures (°C), ignoring NULLs."""

    def _fetch_temp_rows():
        with engine.connect() as connection:
            return connection.execute(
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

    temp_rows = _fetch_temp_rows()
    return (temp_rows,)


@app.cell
def _(engine, text):
    """Manual SQL aggregation: total precipitation (cm), ignoring NULLs."""

    def _fetch_precip_rows():
        with engine.connect() as connection:
            return connection.execute(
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

    precip_rows = _fetch_precip_rows()
    return (precip_rows,)


@app.cell
def _(mo, precip_rows, temp_rows):
    """Join manual aggregates into the target schema shape."""

    def _compute_manual_rows() -> list[dict]:
        def _key(row: dict) -> tuple[str, int]:
            return (row["station_id"], int(row["year"]))

        temps_by_key = {_key(r): dict(r) for r in temp_rows}
        precs_by_key = {_key(r): dict(r) for r in precip_rows}

        rows: list[dict] = []
        for station_id, year in sorted(set(temps_by_key) | set(precs_by_key)):
            k = (station_id, year)
            rows.append(
                {
                    "station_id": station_id,
                    "year": year,
                    "avg_max_temp_c": temps_by_key.get(k, {}).get("avg_max_temp_c"),
                    "avg_min_temp_c": temps_by_key.get(k, {}).get("avg_min_temp_c"),
                    "total_precip_cm": precs_by_key.get(k, {}).get("total_precip_cm"),
                }
            )

        return rows

    manual_rows = _compute_manual_rows()

    header = mo.md(f"## Manual stats rows computed: **{len(manual_rows)}**")
    manual_preview = mo.ui.table(manual_rows[:25])
    view = mo.vstack([header, manual_preview])
    mo.output.replace(view)

    return (manual_rows,)


@app.cell
def _(api_base_url, httpx, manual_rows, mo):
    """Fetch `/api/weather/stats` and compare to manual SQL results.

    Requires the API to be running at `api_base_url`.
    """

    def _fetch_and_compare() -> tuple[list[dict], list[dict]]:
        def _fetch_all_stats() -> list[dict]:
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

        def _key(row: dict) -> tuple[str, int]:
            return (row["station_id"], int(row["year"]))

        def _close(a, b, eps: float = 1e-9) -> bool:
            if a is None and b is None:
                return True
            if a is None or b is None:
                return False
            return abs(float(a) - float(b)) <= eps

        api_items_local = _fetch_all_stats()

        manual_map = {_key(r): r for r in manual_rows}
        api_map = {_key(r): r for r in api_items_local}

        mismatches_local: list[dict] = []
        for station_id, year in sorted(set(manual_map) | set(api_map)):
            k = (station_id, year)
            m = manual_map.get(k)
            a = api_map.get(k)
            if m is None or a is None:
                mismatches_local.append({"key": k, "manual": m, "api": a})
                continue

            if not (
                _close(m.get("avg_max_temp_c"), a.get("avg_max_temp_c"))
                and _close(m.get("avg_min_temp_c"), a.get("avg_min_temp_c"))
                and _close(m.get("total_precip_cm"), a.get("total_precip_cm"))
            ):
                mismatches_local.append({"key": k, "manual": m, "api": a})

        return api_items_local, mismatches_local

    api_items, mismatches = _fetch_and_compare()

    summary = mo.md(
        f"""
    ## API comparison

    - API base URL: `{api_base_url}`
    - API stats rows fetched: **{len(api_items)}**
    - Manual stats rows: **{len(manual_rows)}**
    - Mismatches: **{len(mismatches)}**

    If mismatches is non-zero, verify you ran `wx compute-stats` and that the API points at the same database (`WX_DB_URL`).
    """
    )

    if mismatches:
        preview = mo.ui.table(mismatches[:25])
    else:
        preview = mo.md("No mismatches found.")

    mo.output.replace(mo.vstack([summary, preview]))

    return api_items, mismatches


if __name__ == "__main__":
    app.run()
