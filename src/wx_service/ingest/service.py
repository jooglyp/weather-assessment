from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from wx_service.db.repo import upsert_weather_observations
from wx_service.ingest.parser import parse_row

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestResult:
    files: int
    rows_read: int
    rows_inserted: int
    rows_skipped: int
    rows_bad: int
    duration_s: float


def ingest_directory(
    *,
    session: Session,
    data_dir: Path,
    batch_size: int = 5000,
) -> IngestResult:
    start = time.time()
    data_dir = data_dir.resolve()

    station_files = sorted(data_dir.glob("*.txt"))
    logger.info("ingest_start", extra={"event": "ingest_start", "data_dir": str(data_dir), "station_files": len(station_files)})

    rows_read = 0
    rows_inserted = 0
    rows_bad = 0

    batch: list[dict] = []

    def flush() -> int:
        nonlocal batch
        if not batch:
            return 0
        inserted = upsert_weather_observations(session=session, rows=batch)
        batch = []
        return inserted

    for path in station_files:
        station_id = path.stem
        source_file = path.name

        with path.open("r", encoding="utf-8") as f:
            for lineno, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                rows_read += 1
                try:
                    obs = parse_row(line, station_id=station_id, source_file=source_file)
                except Exception as e:  # noqa: BLE001
                    rows_bad += 1
                    logger.warning(
                        "ingest_bad_row",
                        extra={
                            "event": "ingest_bad_row",
                            "file": source_file,
                            "line": lineno,
                            "error": str(e),
                        },
                    )
                    continue

                batch.append(
                    {
                        "station_id": obs.station_id,
                        "obs_date": obs.obs_date,
                        "max_temp_c": obs.max_temp_c,
                        "min_temp_c": obs.min_temp_c,
                        "precip_mm": obs.precip_mm,
                        "source_file": obs.source_file,
                    }
                )

                if len(batch) >= batch_size:
                    rows_inserted += flush()

    rows_inserted += flush()
    rows_skipped = rows_read - rows_bad - rows_inserted
    duration_s = time.time() - start

    logger.info(
        "ingest_complete",
        extra={
            "event": "ingest_complete",
            "rows_read": rows_read,
            "rows_inserted": rows_inserted,
            "rows_skipped": rows_skipped,
            "rows_bad": rows_bad,
            "duration_s": round(duration_s, 6),
        },
    )

    return IngestResult(
        files=len(station_files),
        rows_read=rows_read,
        rows_inserted=rows_inserted,
        rows_skipped=rows_skipped,
        rows_bad=rows_bad,
        duration_s=duration_s,
    )
