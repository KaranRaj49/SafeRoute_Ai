"""Tests for FastAPI startup, CORS, request correlation, and /api/v1/health."""

from unittest.mock import MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import check_db_connection, get_db
from app.main import create_app


def test_app_startup_and_openapi(app: FastAPI, client: TestClient) -> None:
    """Application starts cleanly and exposes OpenAPI schema with /api/v1/health."""
    assert app.title == "SafeRoute AI"
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    assert "/api/v1/health" in paths


def test_health_endpoint_ok_and_no_secret_leak(client: TestClient) -> None:
    """Health endpoint returns ok status and never leaks OPENAI_API_KEY."""
    resp = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert resp.status_code == 200
    assert "X-Request-ID" in resp.headers
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

    body = resp.json()
    assert body["status"] == "ok"
    assert body["environment"] == "test"
    assert body["subsystems"]["database"]["status"] == "ok"
    assert body["subsystems"]["openai"]["status"] == "ok"
    assert "sk-test-secret" not in resp.text


def test_health_endpoint_degraded_when_db_unavailable(test_settings: Settings) -> None:
    """Health endpoint degrades gracefully without crashing when DB query fails."""
    failing_session = MagicMock(spec=Session)
    failing_session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("db down"))

    app = create_app(settings=test_settings)
    app.dependency_overrides[get_db] = lambda: failing_session

    with TestClient(app) as client:
        resp = client.get("/api/v1/health")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["subsystems"]["database"]["status"] == "unavailable"


def test_database_connection_probe(db_session: Session) -> None:
    """Direct database connection probe succeeds."""
    assert check_db_connection(db_session) is True

