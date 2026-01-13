from __future__ import annotations

import os

import pytest
from alembic import command
from alembic.config import Config


@pytest.mark.integration
def test_migrations_apply_cleanly_on_postgres():
    db_url = os.environ.get("WX_DB_URL")
    if not db_url:
        pytest.skip("WX_DB_URL not set")

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Should be safe/idempotent to run repeatedly.
    command.upgrade(cfg, "head")
