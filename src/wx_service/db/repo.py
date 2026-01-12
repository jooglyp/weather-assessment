from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Generic, TypeVar

from sqlalchemy import Integer, Select, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from wx_service.db.models import WeatherObservation, WeatherYearlyStats

T = TypeVar("T")


@dataclass(frozen=True)
class PagedResult(Generic[T]):
    total: int
    items: list[T]


def _dialect_name(session: Session) -> str:
    bind = session.get_bind()
    return bind.dialect.name


def upsert_weather_observations(*, session: Session, rows: list[dict]) -> int:
    if not rows:
        return 0

    dialect = _dialect_name(session)

    if dialect == "postgresql":
        stmt = (
            pg_insert(WeatherObservation)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["station_id", "obs_date"])
        )
    elif dialect == "sqlite":
        stmt = (
            sqlite_insert(WeatherObservation)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["station_id", "obs_date"])
        )
    else:
        # Best-effort fallback: attempt insert row-by-row and ignore duplicates.
        inserted = 0
        for row in rows:
            try:
                session.add(WeatherObservation(**row))
                session.flush()
                inserted += 1
            except Exception:  # noqa: BLE001
                session.rollback()
        return inserted

    result = session.execute(stmt)
    return int(result.rowcount or 0)


def _apply_weather_filters(
    stmt: Select,
    *,
    station_id: str | None,
    date_from: date | None,
    date_to: date | None,
) -> Select:
    if station_id:
        stmt = stmt.where(WeatherObservation.station_id == station_id)
    if date_from:
        stmt = stmt.where(WeatherObservation.obs_date >= date_from)
    if date_to:
        stmt = stmt.where(WeatherObservation.obs_date <= date_to)
    return stmt


def list_weather_observations(
    *,
    session: Session,
    station_id: str | None,
    date_from: date | None,
    date_to: date | None,
    limit: int,
    offset: int,
) -> PagedResult[WeatherObservation]:
    base = select(WeatherObservation)
    base = _apply_weather_filters(
        base, station_id=station_id, date_from=date_from, date_to=date_to
    )

    total_stmt = select(func.count()).select_from(WeatherObservation)
    total_stmt = _apply_weather_filters(
        total_stmt, station_id=station_id, date_from=date_from, date_to=date_to
    )
    total = int(session.execute(total_stmt).scalar_one())

    items = (
        session.execute(
            base.order_by(WeatherObservation.station_id, WeatherObservation.obs_date)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    return PagedResult(total=total, items=items)


def _year_expr(session: Session):
    dialect = _dialect_name(session)
    if dialect == "sqlite":
        # obs_date is stored as YYYY-MM-DD in SQLite
        return func.cast(func.strftime("%Y", WeatherObservation.obs_date), Integer)
    return func.cast(func.extract("year", WeatherObservation.obs_date), Integer)


def compute_yearly_stats_rows(*, session: Session) -> list[dict]:
    year_col = _year_expr(session).label("year")

    stmt = (
        select(
            WeatherObservation.station_id.label("station_id"),
            year_col,
            func.avg(WeatherObservation.max_temp_c).label("avg_max_temp_c"),
            func.avg(WeatherObservation.min_temp_c).label("avg_min_temp_c"),
            (func.sum(WeatherObservation.precip_mm) / 10.0).label("total_precip_cm"),
        )
        .group_by(WeatherObservation.station_id, year_col)
        .order_by(WeatherObservation.station_id, year_col)
    )

    rows: list[dict] = []
    for r in session.execute(stmt).mappings().all():
        rows.append(
            {
                "station_id": r["station_id"],
                "year": int(r["year"]),
                "avg_max_temp_c": r["avg_max_temp_c"],
                "avg_min_temp_c": r["avg_min_temp_c"],
                "total_precip_cm": r["total_precip_cm"],
            }
        )
    return rows


def upsert_yearly_stats(*, session: Session, rows: list[dict]) -> int:
    if not rows:
        return 0

    dialect = _dialect_name(session)

    if dialect == "postgresql":
        insert_stmt = pg_insert(WeatherYearlyStats).values(rows)
        stmt = insert_stmt.on_conflict_do_update(
            index_elements=["station_id", "year"],
            set_={
                "avg_max_temp_c": insert_stmt.excluded.avg_max_temp_c,
                "avg_min_temp_c": insert_stmt.excluded.avg_min_temp_c,
                "total_precip_cm": insert_stmt.excluded.total_precip_cm,
                "computed_at": func.now(),
            },
        )
    elif dialect == "sqlite":
        insert_stmt = sqlite_insert(WeatherYearlyStats).values(rows)
        stmt = insert_stmt.on_conflict_do_update(
            index_elements=["station_id", "year"],
            set_={
                "avg_max_temp_c": insert_stmt.excluded.avg_max_temp_c,
                "avg_min_temp_c": insert_stmt.excluded.avg_min_temp_c,
                "total_precip_cm": insert_stmt.excluded.total_precip_cm,
                "computed_at": func.now(),
            },
        )
    else:
        # fallback: delete+insert per key
        upserted = 0
        for row in rows:
            session.query(WeatherYearlyStats).filter(
                WeatherYearlyStats.station_id == row["station_id"],
                WeatherYearlyStats.year == row["year"],
            ).delete()
            session.add(WeatherYearlyStats(**row))
            upserted += 1
        return upserted

    result = session.execute(stmt)
    return int(result.rowcount or 0)


def _apply_stats_filters(
    stmt: Select,
    *,
    station_id: str | None,
    year_from: int | None,
    year_to: int | None,
) -> Select:
    if station_id:
        stmt = stmt.where(WeatherYearlyStats.station_id == station_id)
    if year_from is not None:
        stmt = stmt.where(WeatherYearlyStats.year >= year_from)
    if year_to is not None:
        stmt = stmt.where(WeatherYearlyStats.year <= year_to)
    return stmt


def list_yearly_stats(
    *,
    session: Session,
    station_id: str | None,
    year_from: int | None,
    year_to: int | None,
    limit: int,
    offset: int,
) -> PagedResult[WeatherYearlyStats]:
    base = select(WeatherYearlyStats)
    base = _apply_stats_filters(
        base, station_id=station_id, year_from=year_from, year_to=year_to
    )

    total_stmt = select(func.count()).select_from(WeatherYearlyStats)
    total_stmt = _apply_stats_filters(
        total_stmt, station_id=station_id, year_from=year_from, year_to=year_to
    )
    total = int(session.execute(total_stmt).scalar_one())

    items = (
        session.execute(
            base.order_by(WeatherYearlyStats.station_id, WeatherYearlyStats.year)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    return PagedResult(total=total, items=items)
