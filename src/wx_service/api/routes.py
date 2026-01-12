from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from wx_service.api.deps import get_db
from wx_service.api.schemas import (
    PageMeta,
    StatsListResponse,
    WeatherListResponse,
    WeatherObservationOut,
    WeatherStatsOut,
)
from wx_service.db.repo import list_weather_observations, list_yearly_stats
from wx_service.settings import get_settings

router = APIRouter(prefix="/api")


def _clamp_limit(limit: int) -> int:
    settings = get_settings()
    return min(max(1, limit), settings.api_limit_max)


@router.get("/weather", response_model=WeatherListResponse)
def get_weather(
    station_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(get_settings().api_limit_default, ge=1),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> WeatherListResponse:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="date_from must be <= date_to")

    limit = _clamp_limit(limit)
    result = list_weather_observations(
        session=db,
        station_id=station_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )

    items = [
        WeatherObservationOut(
            station_id=o.station_id,
            obs_date=o.obs_date,
            max_temp_c=o.max_temp_c,
            min_temp_c=o.min_temp_c,
            precip_mm=o.precip_mm,
        )
        for o in result.items
    ]

    meta = PageMeta(total=result.total, limit=limit, offset=offset, returned=len(items))
    return WeatherListResponse(meta=meta, items=items)


@router.get("/weather/stats", response_model=StatsListResponse)
def get_stats(
    station_id: str | None = None,
    year_from: int | None = Query(None, ge=0),
    year_to: int | None = Query(None, ge=0),
    limit: int = Query(get_settings().api_limit_default, ge=1),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> StatsListResponse:
    if year_from is not None and year_to is not None and year_from > year_to:
        raise HTTPException(status_code=400, detail="year_from must be <= year_to")

    limit = _clamp_limit(limit)
    result = list_yearly_stats(
        session=db,
        station_id=station_id,
        year_from=year_from,
        year_to=year_to,
        limit=limit,
        offset=offset,
    )

    items = [
        WeatherStatsOut(
            station_id=s.station_id,
            year=s.year,
            avg_max_temp_c=s.avg_max_temp_c,
            avg_min_temp_c=s.avg_min_temp_c,
            total_precip_cm=s.total_precip_cm,
        )
        for s in result.items
    ]

    meta = PageMeta(total=result.total, limit=limit, offset=offset, returned=len(items))
    return StatsListResponse(meta=meta, items=items)
