from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class WeatherObservation(Base):
    __tablename__ = "weather_observation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[str] = mapped_column(String, nullable=False)
    obs_date: Mapped[date] = mapped_column(Date, nullable=False)

    max_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    precip_mm: Mapped[float | None] = mapped_column(Float, nullable=True)

    source_file: Mapped[str | None] = mapped_column(String, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("station_id", "obs_date", name="uq_weather_obs_station_date"),
        Index("ix_weather_obs_station_date", "station_id", "obs_date"),
        Index("ix_weather_obs_date", "obs_date"),
    )


class WeatherYearlyStats(Base):
    __tablename__ = "weather_yearly_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[str] = mapped_column(String, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)

    avg_max_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_min_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_precip_cm: Mapped[float | None] = mapped_column(Float, nullable=True)

    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("station_id", "year", name="uq_yearly_station_year"),
        Index("ix_yearly_station_year", "station_id", "year"),
        Index("ix_yearly_year", "year"),
    )
