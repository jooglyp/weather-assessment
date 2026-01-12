from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config


def alembic_upgrade_head(*, db_url: str | None = None) -> None:
    """Programmatic `alembic upgrade head`.

    Useful for integration tests or scripts.
    """

    cfg = Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))
    if db_url is None:
        db_url = os.environ.get("WX_DB_URL")
    if db_url:
        cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
