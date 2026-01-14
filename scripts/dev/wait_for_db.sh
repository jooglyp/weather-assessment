#!/usr/bin/env bash
set -euo pipefail

: "${WX_DB_URL:?WX_DB_URL must be set}"

uv run python - <<'PY'
import os
import sys
import time
from sqlalchemy import create_engine, text

url = os.environ["WX_DB_URL"]
engine = create_engine(url, pool_pre_ping=True)

deadline = time.time() + 60
last_err = None
while time.time() < deadline:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("db_ready")
        sys.exit(0)
    except Exception as e:  # noqa: BLE001
        last_err = e
        time.sleep(1)

print(f"db_not_ready error={last_err}")
sys.exit(1)
PY
