from __future__ import annotations

import json
import logging
from pathlib import Path

import typer
import uvicorn

from wx_service.db.engine import create_db_engine
from wx_service.db.session import create_session_factory
from wx_service.ingest.service import ingest_directory
from wx_service.diag.db import get_db_identity, mask_db_url
from wx_service.logging import configure_logging
from wx_service.settings import Settings, get_settings
from wx_service.stats.service import compute_yearly_stats

app = typer.Typer(add_completion=False)
diag_app = typer.Typer(add_completion=False)
app.add_typer(diag_app, name="diag")
logger = logging.getLogger(__name__)


def _settings(db_url: str | None, log_level: str | None) -> Settings:
    s = get_settings()
    if db_url:
        s = s.model_copy(update={"db_url": db_url})
    if log_level:
        s = s.model_copy(update={"log_level": log_level})
    return s


@app.command("ingest")
def ingest(
    data_dir: Path = typer.Option(..., "--data-dir", exists=True, file_okay=False, dir_okay=True),
    db_url: str | None = typer.Option(None, "--db-url"),
    log_level: str | None = typer.Option(None, "--log-level"),
    batch_size: int = typer.Option(5000, "--batch-size", min=1),
    max_files: int | None = typer.Option(None, "--max-files", min=1),
    max_rows_per_file: int | None = typer.Option(None, "--max-rows-per-file", min=1),
    dry_run: bool = typer.Option(False, "--dry-run"),
    progress_every_rows: int = typer.Option(50_000, "--progress-every-rows", min=1),
    heartbeat_s: float = typer.Option(15.0, "--heartbeat-s", min=0.0),
) -> None:
    s = _settings(db_url, log_level)
    configure_logging(s.log_level)

    engine = create_db_engine(s.db_url)

    try:
        ident = get_db_identity(engine=engine)
        logger.info(
            "db_identity",
            extra={"event": "db_identity", **ident.to_dict(), "db_url": mask_db_url(s.db_url)},
        )
    except Exception:
        logger.exception("db_identity_failed")

    factory = create_session_factory(engine)

    with factory() as session:
        ingest_directory(
            session=session,
            data_dir=data_dir,
            batch_size=batch_size,
            max_files=max_files,
            max_rows_per_file=max_rows_per_file,
            dry_run=dry_run,
            progress_every_rows=progress_every_rows,
            heartbeat_s=heartbeat_s,
        )


@app.command("compute-stats")
def compute_stats(
    db_url: str | None = typer.Option(None, "--db-url"),
    log_level: str | None = typer.Option(None, "--log-level"),
) -> None:
    s = _settings(db_url, log_level)
    configure_logging(s.log_level)

    engine = create_db_engine(s.db_url)

    try:
        ident = get_db_identity(engine=engine)
        logger.info(
            "db_identity",
            extra={"event": "db_identity", **ident.to_dict(), "db_url": mask_db_url(s.db_url)},
        )
    except Exception:
        logger.exception("db_identity_failed")

    factory = create_session_factory(engine)

    with factory() as session:
        compute_yearly_stats(session=session)
        session.commit()


@app.command("api")
def api(
    db_url: str | None = typer.Option(None, "--db-url"),
    log_level: str | None = typer.Option(None, "--log-level"),
    host: str | None = typer.Option(None, "--host"),
    port: int | None = typer.Option(None, "--port"),
    reload: bool = typer.Option(False, "--reload"),
) -> None:
    s = _settings(db_url, log_level)
    configure_logging(s.log_level)

    try:
        engine = create_db_engine(s.db_url)
        ident = get_db_identity(engine=engine)
        logger.info(
            "db_identity",
            extra={"event": "db_identity", **ident.to_dict(), "db_url": mask_db_url(s.db_url)},
        )
    except Exception:
        logger.exception("db_identity_failed")

    api_host = host or s.api_host
    api_port = port or s.api_port

    logger.info(
        "api_start",
        extra={"event": "api_start", "host": api_host, "port": api_port},
    )

    uvicorn.run(
        "wx_service.api.app:create_app",
        factory=True,
        host=api_host,
        port=api_port,
        reload=reload,
        log_level=s.log_level.lower(),
    )


@diag_app.command("db")
def diag_db(
    db_url: str | None = typer.Option(None, "--db-url"),
    pretty: bool = typer.Option(True, "--pretty/--compact"),
    show_url: bool = typer.Option(False, "--show-url"),
) -> None:
    """Print a JSON payload proving which DB instance is in use."""
    s = _settings(db_url, None)
    engine = create_db_engine(s.db_url)
    ident = get_db_identity(engine=engine)

    payload = ident.to_dict()
    payload["db_url"] = s.db_url if show_url else mask_db_url(s.db_url)

    if pretty:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(json.dumps(payload, separators=(",", ":"), sort_keys=True))
