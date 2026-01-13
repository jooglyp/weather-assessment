from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy.orm import Session

from wx_service.db.engine import create_db_engine
from wx_service.db.session import create_session_factory
from wx_service.settings import get_settings


@lru_cache(maxsize=4)
def _cached_factory(db_url: str):
    engine = create_db_engine(db_url)
    return create_session_factory(engine)


def get_db() -> Generator[Session, None, None]:
    settings = get_settings()
    factory = _cached_factory(settings.db_url)

    session = factory()
    try:
        yield session
    finally:
        session.close()
