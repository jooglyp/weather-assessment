from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url

from wx_service.db.engine import create_db_engine


@dataclass(frozen=True)
class DbIdentity:
    inet_server_addr: str | None
    inet_server_port: int | None
    current_database: str
    current_user: str
    version: str
    postmaster_start_time: str | None
    fingerprint: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "inet_server_addr": self.inet_server_addr,
            "inet_server_port": self.inet_server_port,
            "current_database": self.current_database,
            "current_user": self.current_user,
            "version": self.version,
            "postmaster_start_time": self.postmaster_start_time,
            "fingerprint": self.fingerprint,
        }


_DB_IDENTITY_SQL = text(
    """
    SELECT
      inet_server_addr()::text AS inet_server_addr,
      inet_server_port() AS inet_server_port,
      current_database() AS current_database,
      current_user AS current_user,
      version() AS version,
      pg_postmaster_start_time()::text AS postmaster_start_time
    """
)


def mask_db_url(db_url: str) -> str:
    """Return db_url with password redacted (if present)."""
    url = make_url(db_url)
    if url.password is None:
        return str(url)
    return str(url.set(password="***"))


def _fingerprint(payload: dict[str, Any]) -> str:
    # Fingerprint should be stable for a given running DB instance.
    # Including postmaster_start_time differentiates restarts.
    normalized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_db_identity(*, engine: Engine) -> DbIdentity:
    """Query the connected Postgres instance for identifying information."""
    with engine.connect() as conn:
        row = conn.execute(_DB_IDENTITY_SQL).mappings().one()

    payload = {
        "inet_server_addr": row.get("inet_server_addr"),
        "inet_server_port": row.get("inet_server_port"),
        "current_database": row["current_database"],
        "current_user": row["current_user"],
        "version": row["version"],
        "postmaster_start_time": row.get("postmaster_start_time"),
    }

    return DbIdentity(
        inet_server_addr=payload["inet_server_addr"],
        inet_server_port=payload["inet_server_port"],
        current_database=payload["current_database"],
        current_user=payload["current_user"],
        version=payload["version"],
        postmaster_start_time=payload["postmaster_start_time"],
        fingerprint=_fingerprint(payload),
    )


def get_db_identity_from_url(db_url: str) -> DbIdentity:
    engine = create_db_engine(db_url)
    return get_db_identity(engine=engine)
