"""Shared pytest fixtures for isolated backend tests."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.database.session import build_engine, get_db
from app.main import create_app
from app.models import Base


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Return isolated test settings backed by a temporary SQLite database."""
    db_file = tmp_path / "test_saferoute.db"
    return Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite+pysqlite:///{db_file.as_posix()}",
        OPENAI_API_KEY="sk-test-secret-do-not-expose",
        CORS_ORIGINS=["http://localhost:5173"],
    )


@pytest.fixture
def db_engine(test_settings: Settings) -> Generator[Engine, None, None]:
    """Create a fresh SQLite engine and schema per test."""
    engine = build_engine(test_settings.DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    """Provide an isolated SQLAlchemy session for each test."""
    factory = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def app(test_settings: Settings, db_session: Session) -> FastAPI:
    """Create FastAPI app with overridden DB session dependency."""
    application = create_app(settings=test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    application.dependency_overrides[get_db] = _override_get_db
    application.dependency_overrides[get_settings] = lambda: test_settings
    return application


@pytest.fixture
def client(app: FastAPI) -> Generator[TestClient, None, None]:
    """Return FastAPI TestClient."""
    with TestClient(app) as test_client:
        yield test_client

