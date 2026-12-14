"""Tests for Pydantic schema validation and centralized error handling."""

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.exceptions import ResourceNotFoundError
from app.schemas.hazard import HazardIntakeRequest
from app.schemas.route import RouteAssessRequest


def test_hazard_intake_schema_coordinate_bounds() -> None:
    """Pydantic rejects out-of-range latitude/longitude values."""
    with pytest.raises(ValidationError):
        HazardIntakeRequest(
            description="Flooding near Clifton",
            latitude=120.0,
            longitude=67.0,
        )


def test_route_assess_schema_defaults() -> None:
    """RouteAssessRequest applies passenger_car default profile."""
    req = RouteAssessRequest(origin_text="Saddar", destination_text="Clifton")
    assert req.vehicle_profile == "passenger_car"


def test_centralized_domain_and_unhandled_error_envelopes(app: FastAPI) -> None:
    """Domain errors and unhandled exceptions return consistent ErrorResponse JSON."""
    probe_router = APIRouter()

    @probe_router.get("/api/v1/_test/not-found")
    def trigger_not_found() -> None:
        raise ResourceNotFoundError("HazardReport", "abc-123")

    @probe_router.get("/api/v1/_test/crash")
    def trigger_crash() -> None:
        raise RuntimeError("sensitive internal detail")

    @probe_router.get("/api/v1/_test/validation")
    def trigger_validation(value: int) -> dict[str, int]:
        return {"value": value}

    app.include_router(probe_router)

    with TestClient(app, raise_server_exceptions=False) as client:
        r404 = client.get("/api/v1/_test/not-found")
        assert r404.status_code == 404
        err_404 = r404.json()["error"]
        assert err_404["code"] == "RESOURCE_NOT_FOUND"
        assert "request_id" in err_404

        r500 = client.get("/api/v1/_test/crash")
        assert r500.status_code == 500
        err_500 = r500.json()["error"]
        assert err_500["code"] == "INTERNAL_SERVER_ERROR"
        assert "sensitive internal detail" not in r500.text

        secret_value = "submitted-private-value"
        invalid = client.get("/api/v1/_test/validation", params={"value": secret_value})
        assert invalid.status_code == 422
        assert secret_value not in invalid.text
        assert "input" not in invalid.json()["error"]["details"]["errors"][0]

