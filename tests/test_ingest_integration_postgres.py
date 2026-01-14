from __future__ import annotations

import os
from pathlib import Path

import pytest
from sqlalchemy import func, select

from wx_service.db.engine import create_db_engine
from wx_service.db.models import WeatherObservation
from wx_service.db.session import create_session_factory
from wx_service.ingest.service import ingest_directory


@pytest.mark.integration
def test_ingest_writes_rows_on_postgres(tmp_path: Path):
    db_url = os.environ.get("WX_DB_URL")
    if not db_url:
        pytest.skip("WX_DB_URL not set")

    data_dir = tmp_path / "wx_data"
    data_dir.mkdir(parents=True)

    (data_dir / "USC0010.txt").write_text(
        "19850101\t100\t50\t10\n19850102\t110\t60\t-9999\n",
        encoding="utf-8",
    )

    engine = create_db_engine(db_url)
    factory = create_session_factory(engine)

    with factory() as s:
        ingest_directory(session=s, data_dir=data_dir, batch_size=1)

    with factory() as s2:
        count = s2.execute(select(func.count()).select_from(WeatherObservation)).scalar_one()

    assert int(count) == 2
