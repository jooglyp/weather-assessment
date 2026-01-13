from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class PageMeta(BaseModel):
    total: int
    limit: int
    offset: int
    returned: int


class WeatherObservationOut(BaseModel):
    station_id: str
    obs_date: date
    max_temp_c: float | None
    min_temp_c: float | None
    precip_mm: float | None


class WeatherStatsOut(BaseModel):
    station_id: str
    year: int
    avg_max_temp_c: float | None
    avg_min_temp_c: float | None
    total_precip_cm: float | None


class WeatherListResponse(BaseModel):
    meta: PageMeta
    items: list[WeatherObservationOut] = Field(default_factory=list)


class StatsListResponse(BaseModel):
    meta: PageMeta
    items: list[WeatherStatsOut] = Field(default_factory=list)
