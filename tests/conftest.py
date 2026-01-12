from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from wx_service.api.app import create_app
from wx_service.api.deps import get_db
from wx_service.db.models import Base, WeatherObservation


@pytest.fixture()
def sqlite_engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture()
def db_session(sqlite_engine) -> Generator[Session, None, None]:
    factory = sessionmaker(bind=sqlite_engine, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _set_default_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WX_API_LIMIT_DEFAULT", "100")
    monkeypatch.setenv("WX_API_LIMIT_MAX", "1000")


@pytest.fixture()
def seed_observation(db_session: Session):
    def _seed(**kwargs):
        obs = WeatherObservation(**kwargs)
        db_session.add(obs)
        db_session.commit()
        return obs

    return _seed
