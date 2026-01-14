from __future__ import annotations

import json
import os
import subprocess
from typing import Any

import hashlib

from sqlalchemy.engine.url import make_url

from wx_service.diag.db import get_db_identity_from_url, mask_db_url


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True)


def _print_cmd(title: str, cmd: list[str]) -> None:
    print(f"\n== {title} ==")
    print("$", " ".join(cmd))
    p = subprocess.run(cmd)
    if p.returncode != 0:
        raise SystemExit(p.returncode)


def _get_compose_db_identity() -> dict[str, Any]:
    query = (
        "SELECT json_build_object("
        "'inet_server_addr', inet_server_addr()::text, "
        "'inet_server_port', inet_server_port(), "
        "'current_database', current_database(), "
        "'current_user', current_user, "
        "'version', version(), "
        "'postmaster_start_time', pg_postmaster_start_time()::text"
        ");"
    )
    cmd = [
        "docker",
        "compose",
        "exec",
        "-T",
        "db",
        "psql",
        "-U",
        os.environ.get("POSTGRES_USER", "wx"),
        "-d",
        os.environ.get("POSTGRES_DB", "wx"),
        "-At",
        "-c",
        query,
    ]

    p = _run(cmd)
    if p.returncode != 0:
        raise RuntimeError(
            "Failed to query DB identity inside Compose db container.\n"
            f"stdout:\n{p.stdout}\n\nstderr:\n{p.stderr}"
        )

    line = p.stdout.strip().splitlines()[-1]
    ident = json.loads(line)

    payload = {
        "inet_server_addr": ident.get("inet_server_addr"),
        "inet_server_port": ident.get("inet_server_port"),
        "current_database": ident.get("current_database"),
        "current_user": ident.get("current_user"),
        "version": ident.get("version"),
        "postmaster_start_time": ident.get("postmaster_start_time"),
    }
    normalized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    ident["fingerprint"] = hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    return ident


def _get_published_db_port() -> int | None:
    p = _run(["docker", "compose", "port", "db", "5432"])
    if p.returncode != 0:
        return None

    # Example outputs:
    # 0.0.0.0:5432
    # :::5432
    s = p.stdout.strip().splitlines()[-1]
    if ":" not in s:
        return None
    return int(s.rsplit(":", 1)[-1])


def main() -> int:
    _print_cmd("docker compose ps", ["docker", "compose", "ps"])

    published_port = _get_published_db_port()
    print("\n== docker compose port db 5432 ==")
    print(published_port if published_port is not None else "(unavailable)")

    wx_db_url = os.environ.get("WX_DB_URL")
    if not wx_db_url:
        print("ERROR: WX_DB_URL is not set in the current environment.")
        print("Run via: uv run --env-file .env python scripts/dev/smoke_db.py")
        return 2

    url = make_url(wx_db_url)
    masked = mask_db_url(wx_db_url)

    mode = "docker" if (url.host == "db") else "host"
    print("\n== mode ==")
    print(mode)
    print("\n== WX_DB_URL (masked) ==")
    print(masked)

    compose_ident = _get_compose_db_identity()
    print("\n== compose db identity ==")
    print(json.dumps(compose_ident, indent=2, sort_keys=True))

    if mode == "docker":
        if url.port not in (None, 5432):
            print("\nERROR: Docker-mode WX_DB_URL should point at db:5432.")
            print(f"Found: host={url.host!r} port={url.port!r}")
            return 2

        # When running inside Compose network, the compose identity check is sufficient.
        return 0

    # host mode
    if published_port is not None and url.port is not None and url.port != published_port:
        print(
            "\nERROR: WX_DB_URL points to a different port than the Compose db publishes."
        )
        print(f"- WX_DB_URL port: {url.port}")
        print(f"- docker compose published port: {published_port}")
        print("Fix: update WX_DB_URL_HOST/WX_DB_URL in .env to match the published port.")
        return 2

    try:
        host_ident_obj = get_db_identity_from_url(wx_db_url)
    except Exception as e:
        print("\nERROR: Host-side connection failed before opening marimo.")
        print(f"Reason: {e}")
        print("\nFix options:")
        print("- Ensure the Compose db is running: docker compose up -d db")
        print("- Align credentials without data loss: make db-fix-creds")
        print("- Or reset the dev DB volume: make db-reset")
        return 1

    host_ident = host_ident_obj.to_dict()
    print("\n== host db identity (from WX_DB_URL) ==")
    print(json.dumps(host_ident, indent=2, sort_keys=True))

    if host_ident_obj.fingerprint != compose_ident.get("fingerprint"):
        print("\nERROR: WX_DB_URL appears to target a different Postgres than the Compose db.")
        print("This is the root cause of marimo password/auth confusion in WSL.")
        print("\nFix:")
        print("- Ensure WX_DB_URL_HOST/WX_DB_URL uses localhost:<published_port>")
        print("- Or run marimo inside Docker: docker compose up notebook")
        return 1

    print("\nOK: WX_DB_URL targets the Compose Postgres instance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
