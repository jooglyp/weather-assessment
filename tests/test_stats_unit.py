from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from wx_service.db.models import WeatherObservation, WeatherYearlyStats
from wx_service.stats.service import compute_yearly_stats


def test_compute_stats_correctness_and_nulls(db_session: Session):
    db_session.add_all(
        [
            WeatherObservation(
                station_id="S1",
                obs_date=date(1985, 1, 1),
                max_temp_c=10.0,
                min_temp_c=0.0,
                precip_mm=10.0,
                source_file="S1.txt",
            ),
            WeatherObservation(
                station_id="S1",
                obs_date=date(1985, 1, 2),
                max_temp_c=20.0,
                min_temp_c=None,
                precip_mm=None,
                source_file="S1.txt",
            ),
            WeatherObservation(
                station_id="S2",
                obs_date=date(1985, 1, 1),
                max_temp_c=None,
                min_temp_c=None,
                precip_mm=None,
                source_file="S2.txt",
            ),
        ]
    )
    db_session.commit()

    compute_yearly_stats(session=db_session)
    db_session.commit()

    rows = db_session.execute(
        select(WeatherYearlyStats).order_by(
            WeatherYearlyStats.station_id, WeatherYearlyStats.year
        )
    ).scalars().all()

    assert len(rows) == 2

    s1 = rows[0]
    assert s1.station_id == "S1"
    assert s1.year == 1985
    assert s1.avg_max_temp_c == 15.0
    assert s1.avg_min_temp_c == 0.0
    assert s1.total_precip_cm == 1.0  # 10.0 mm / 10 = 1.0 cm

    s2 = rows[1]
    assert s2.station_id == "S2"
    assert s2.year == 1985
    assert s2.avg_max_temp_c is None
    assert s2.avg_min_temp_c is None
    assert s2.total_precip_cm is None
