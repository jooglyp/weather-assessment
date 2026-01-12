from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from wx_service.db.repo import compute_yearly_stats_rows, upsert_yearly_stats

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ComputeStatsResult:
    rows_computed: int
    rows_upserted: int
    duration_s: float


def compute_yearly_stats(*, session: Session) -> ComputeStatsResult:
    start = time.time()
    logger.info("compute_stats_start", extra={"event": "compute_stats_start"})

    computed = compute_yearly_stats_rows(session=session)
    rows_computed = len(computed)

    rows_upserted = upsert_yearly_stats(session=session, rows=computed)
    duration_s = time.time() - start

    logger.info(
        "compute_stats_complete",
        extra={
            "event": "compute_stats_complete",
            "rows_computed": rows_computed,
            "rows_upserted": rows_upserted,
            "duration_s": round(duration_s, 6),
        },
    )

    return ComputeStatsResult(
        rows_computed=rows_computed,
        rows_upserted=rows_upserted,
        duration_s=duration_s,
    )
