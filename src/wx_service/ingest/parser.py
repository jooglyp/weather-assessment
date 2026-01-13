from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable


MISSING_VALUE = -9999


@dataclass(frozen=True)
class ParsedObservation:
    station_id: str
    obs_date: date
    max_temp_c: float | None
    min_temp_c: float | None
    precip_mm: float | None
    source_file: str | None = None


def _parse_date(value: str) -> date:
    try:
        return datetime.strptime(value.strip(), "%Y%m%d").date()
    except ValueError as e:
        raise ValueError(f"invalid date '{value}'") from e


def _parse_scaled_int(value: str, *, scale: float) -> float | None:
    raw = int(value.strip())
    if raw == MISSING_VALUE:
        return None
    return raw / scale


def parse_row(line: str, *, station_id: str, source_file: str | None) -> ParsedObservation:
    parts = line.strip().split()
    if not parts:
        raise ValueError("empty row")
    if len(parts) != 4:
        raise ValueError(f"expected 4 columns, got {len(parts)}")

    obs_date = _parse_date(parts[0])
    max_temp_c = _parse_scaled_int(parts[1], scale=10.0)
    min_temp_c = _parse_scaled_int(parts[2], scale=10.0)
    precip_mm = _parse_scaled_int(parts[3], scale=10.0)

    return ParsedObservation(
        station_id=station_id,
        obs_date=obs_date,
        max_temp_c=max_temp_c,
        min_temp_c=min_temp_c,
        precip_mm=precip_mm,
        source_file=source_file,
    )


def iter_station_file(path: Path) -> Iterable[tuple[int, str]]:
    with path.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            yield lineno, line
