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
    commit_every_flush: bool = True,
    flush_on_file_end: bool = True,
    progress_every_rows: int = 50_000,
    heartbeat_s: float = 15.0,
    max_files: int | None = None,
    max_rows_per_file: int | None = None,
    dry_run: bool = False,
) -> IngestResult:
    start = time.time()
    data_dir = data_dir.resolve()

    station_files_all = sorted(data_dir.glob("*.txt"))
    station_files = station_files_all[:max_files] if max_files else station_files_all
    logger.info(
        "ingest_start",
        extra={
            "event": "ingest_start",
            "data_dir": str(data_dir),
            "station_files": len(station_files),
            "batch_size": batch_size,
            "commit_every_flush": commit_every_flush,
            "flush_on_file_end": flush_on_file_end,
            "progress_every_rows": progress_every_rows,
            "heartbeat_s": heartbeat_s,
            "max_files": max_files,
            "max_rows_per_file": max_rows_per_file,
            "dry_run": dry_run,
        },
    )

    rows_read = 0
    rows_inserted = 0
    rows_bad = 0
    files_done = 0
    last_progress_logged_at_rows = 0
    last_heartbeat_at = time.time()

    batch: list[dict] = []

    def flush(*, reason: str, file: str | None) -> int:
        nonlocal batch
        if not batch:
            return 0
        if dry_run:
            batch = []
            return 0

        try:
            inserted = upsert_weather_observations(session=session, rows=batch)
            if commit_every_flush:
                session.commit()
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception(
                "ingest_db_error",
                extra={
                    "event": "ingest_db_error",
                    "reason": reason,
                    "file": file,
                    "batch_rows": len(batch),
                },
            )
            raise
        batch = []
        return inserted

    for path in station_files:
        station_id = path.stem
        source_file = path.name

        logger.info(
            "ingest_file_start",
            extra={"event": "ingest_file_start", "file": source_file, "station_id": station_id},
        )

        file_rows_read = 0

        with path.open("r", encoding="utf-8") as f:
            for lineno, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                rows_read += 1
                file_rows_read += 1

                if max_rows_per_file and file_rows_read > max_rows_per_file:
                    break

                now = time.time()
                if heartbeat_s > 0 and (now - last_heartbeat_at) >= heartbeat_s:
                    logger.info(
                        "ingest_heartbeat",
                        extra={
                            "event": "ingest_heartbeat",
                            "rows_read": rows_read,
                            "rows_inserted": rows_inserted,
                            "rows_bad": rows_bad,
                            "files_done": files_done,
                            "file": source_file,
                            "line": lineno,
                        },
                    )
                    last_heartbeat_at = now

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
                    inserted = flush(reason="batch_full", file=source_file)
                    rows_inserted += inserted
                    if inserted or (rows_read - last_progress_logged_at_rows) >= progress_every_rows:
                        logger.info(
                            "ingest_progress",
                            extra={
                                "event": "ingest_progress",
                                "rows_read": rows_read,
                                "rows_inserted": rows_inserted,
                                "rows_bad": rows_bad,
                                "files_done": files_done,
                                "file": source_file,
                                "line": lineno,
                                "committed": commit_every_flush,
                            },
                        )
                        last_progress_logged_at_rows = rows_read

        if flush_on_file_end:
            inserted = flush(reason="file_end", file=source_file)
            rows_inserted += inserted

        files_done += 1
        logger.info(
            "ingest_file_complete",
            extra={
                "event": "ingest_file_complete",
                "file": source_file,
                "station_id": station_id,
                "files_done": files_done,
                "rows_read": rows_read,
                "rows_inserted": rows_inserted,
                "rows_bad": rows_bad,
            },
        )

    rows_inserted += flush(reason="final", file=None)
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
