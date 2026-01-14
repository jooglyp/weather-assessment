from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from wx_service.db.models import WeatherObservation
from wx_service.ingest.service import ingest_directory


def test_ingest_is_idempotent(tmp_path: Path, db_session: Session):
    data_dir = tmp_path / "data" / "wx_data"
    data_dir.mkdir()

    station_file = data_dir / "USC0010.txt"
    station_file.write_text(
        "19850101\t100\t50\t10\n19850102\t110\t60\t-9999\n",
        encoding="utf-8",
    )

    r1 = ingest_directory(session=db_session, data_dir=data_dir, batch_size=100)
    assert not db_session.in_transaction()

    count1 = db_session.execute(select(func.count()).select_from(WeatherObservation)).scalar_one()

    r2 = ingest_directory(session=db_session, data_dir=data_dir, batch_size=100)
    assert not db_session.in_transaction()

    count2 = db_session.execute(select(func.count()).select_from(WeatherObservation)).scalar_one()

    assert r1.rows_inserted == 2
    assert r2.rows_inserted == 0
    assert count1 == 2
    assert count2 == 2
