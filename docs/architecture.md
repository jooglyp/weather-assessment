# Architecture

## Overview
This project ingests raw weather observations from station text files, stores them idempotently in Postgres (or SQLite for unit tests), computes per-station yearly statistics, and serves both datasets via a FastAPI REST API.

## Layers
- `wx_service.settings`: environment-driven configuration (Pydantic Settings)
- `wx_service.db.*`: SQLAlchemy engine/session/models/repository
- `wx_service.ingest.*`: parsing + ingestion orchestration
- `wx_service.stats.*`: stats computation + upsert
- `wx_service.api.*`: FastAPI app, routes, schemas, dependencies
- `wx_service.cli.*`: Typer CLI entrypoints

## Idempotency
- Weather observations are unique on `(station_id, obs_date)`.
- Yearly stats are unique on `(station_id, year)`.
- Upserts are implemented using dialect-specific `INSERT .. ON CONFLICT` (Postgres) and `INSERT .. ON CONFLICT` (SQLite 3.24+).

## Units
- Input temps are tenths of °C; stored in DB as °C.
- Input precip is tenths of mm; stored in DB as mm.
- Stats total precip is stored as cm (computed as `sum(precip_mm) / 10.0`).
