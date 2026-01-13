from __future__ import annotations

import pytest

from wx_service.ingest.parser import parse_row


def test_parse_row_conversions_and_missing():
    obs = parse_row(
        "19850101\t100\t-9999\t10",
        station_id="USC0010",
        source_file="USC0010.txt",
    )

    assert obs.station_id == "USC0010"
    assert str(obs.obs_date) == "1985-01-01"
    assert obs.max_temp_c == 10.0
    assert obs.min_temp_c is None
    assert obs.precip_mm == 1.0


def test_parse_row_rejects_bad_columns():
    with pytest.raises(ValueError):
        parse_row("19850101\t1\t2", station_id="S", source_file=None)


def test_parse_row_rejects_bad_date():
    with pytest.raises(ValueError):
        parse_row("1985-01-01\t1\t2\t3", station_id="S", source_file=None)
