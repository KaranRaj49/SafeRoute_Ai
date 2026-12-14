"""Comprehensive tests for Module 04: Geocoding, OSRM, GeoJSON, SpatialRisk, and DB wiring."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError, ValidationDomainError
from app.graph.factory import build_production_graph_dependencies
from app.graph.workflow import build_saferoute_graph, initial_state, invoke_or_resume_graph
from app.schemas.common import VehicleProfile
from app.services.geocoding.hybrid import HybridKarachiGeocoder
from app.services.geojson_utils import (
    hazard_to_geojson_feature,
    route_to_geojson_feature,
    to_feature_collection,
    validate_wgs84_coordinates,
)
from app.services.hazard_service import HazardService
from app.services.routing.base import OsrmRouteCandidate
from app.services.routing.osrm_client import OSRMClient
from app.services.spatial_risk import ActiveHazardRecord, SpatialRiskEngine


def test_coordinate_validation_and_geojson_helpers() -> None:
    lat, lng = validate_wgs84_coordinates(24.8607, 67.0011)
    assert (lat, lng) == (24.8607, 67.0011)

    with pytest.raises(ValidationDomainError):
        validate_wgs84_coordinates(float("nan"), 67.0)
    with pytest.raises(ValidationDomainError):
        validate_wgs84_coordinates(95.0, 67.0)
    with pytest.raises(ValidationDomainError):
        validate_wgs84_coordinates(24.8, 190.0)

    h_feat = hazard_to_geojson_feature(
        lat=24.8648, lng=67.0604, properties={"title": "Nursery Waterlogging"}
    )
    r_feat = route_to_geojson_feature(
        geometry={"type": "LineString", "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]]},
        properties={"rank_order": 1},
    )
    fc = to_feature_collection([h_feat, r_feat])
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 2
    assert h_feat["geometry"]["coordinates"] == [67.0604, 24.8648]


def test_hybrid_geocoder_reverse_geocode_karachi_landmark(test_settings: Settings) -> None:
    geocoder = HybridKarachiGeocoder(test_settings, enable_nominatim=False)
    # Near JPMC (24.8524, 67.0439)
    label = geocoder.reverse_geocode(24.8526, 67.0441)
    assert label is not None
    assert "JPMC" in label


def test_osrm_client_parses_alternatives_and_snap_warnings(test_settings: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/route/v1/driving/" in request.url.path
        assert request.url.params["geometries"] == "geojson"
        assert request.url.params["alternatives"] == "3"
        return httpx.Response(
            200,
            json={
                "code": "Ok",
                "waypoints": [
                    {"distance": 12.5, "location": [67.0282, 24.8622]},
                    {"distance": 620.0, "location": [67.0439, 24.8524]},
                ],
                "routes": [
                    {
                        "distance": 3420.5,
                        "duration": 410.0,
                        "legs": [{"summary": "Shahrah-e-Faisal"}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]],
                        },
                    },
                    {
                        "distance": 4200.0,
                        "duration": 490.0,
                        "legs": [{"summary": "Korangi Road"}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [
                                [67.0282, 24.8622],
                                [67.0650, 24.8350],
                                [67.0439, 24.8524],
                            ],
                        },
                    },
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    osrm = OSRMClient(test_settings, http_client=client)
    res = osrm.get_routes(
        origin_lat=24.8622, origin_lng=67.0282, dest_lat=24.8524, dest_lng=67.0439
    )
    assert len(res.candidates) == 2
    assert res.candidates[0].corridor_summary == "Shahrah-e-Faisal"
    assert len(res.snap_warnings) == 1
    assert "destination" in res.snap_warnings[0]


def test_osrm_client_raises_on_error_code(test_settings: Settings) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": "NoRoute", "routes": []})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    osrm = OSRMClient(test_settings, http_client=client)
    with pytest.raises(ExternalServiceUnavailableError):
        osrm.get_routes(
            origin_lat=24.8622, origin_lng=67.0282, dest_lat=24.8524, dest_lng=67.0439
        )


def test_spatial_risk_engine_all_six_risk_factors() -> None:
    now = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)
    route = OsrmRouteCandidate(
        route_index=0,
        distance_meters=3000.0,
        duration_seconds=360.0,
        geometry_geojson={
            "type": "LineString",
            "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]],
        },
    )
    mid_lat = (24.8622 + 24.8524) / 2
    mid_lng = (67.0282 + 67.0439) / 2

    recent_verified_flood = ActiveHazardRecord(
        id=uuid4(),
        title="Recent Verified Flood",
        hazard_type="flooding",
        severity="high",
        verification_status="verified",
        latitude=mid_lat,
        longitude=mid_lng,
        passability="blocked_for_cars",
        is_simulated=True,
        reported_at=now - timedelta(hours=1),
    )
    old_unverified_pothole = ActiveHazardRecord(
        id=uuid4(),
        title="Old Unverified Pothole",
        hazard_type="pothole_damage",
        severity="low",
        verification_status="unverified",
        latitude=mid_lat + 0.0008,  # ~88m away -> near_corridor
        longitude=mid_lng,
        passability="passable_with_caution",
        is_simulated=False,
        reported_at=now - timedelta(hours=48),
    )
    far_away_hazard = ActiveHazardRecord(
        id=uuid4(),
        title="Far Away Accident",
        hazard_type="accident",
        severity="critical",
        verification_status="verified",
        latitude=mid_lat + 0.01,  # > 1 km away -> ignored
        longitude=mid_lng,
        passability="impassable",
        is_simulated=True,
        reported_at=now,
    )

    scored = SpatialRiskEngine.evaluate_routes(
        candidates=[route],
        hazards=[recent_verified_flood, old_unverified_pothole, far_away_hazard],
        vehicle_profile=VehicleProfile.PASSENGER_CAR,
        now=now,
    )
    assert len(scored) == 1
    res = scored[0]
    assert res.nearby_incident_count == 2
    assert res.matched_hazards[0]["intersects_route"] is True
    assert res.matched_hazards[0]["proximity_band"] == "direct_intersection"
    assert res.matched_hazards[1]["intersects_route"] is False
    assert res.matched_hazards[1]["proximity_band"] == "near_corridor"
    assert res.matched_hazards[0]["penalty_points"] > res.matched_hazards[1]["penalty_points"]


def test_db_hazards_connected_to_langgraph_route_assessment(
    db_session, test_settings: Settings
) -> None:
    """End-to-end: DB HazardService + Mocked OSRM HTTPX + Production GraphDependencies."""
    mid_lat = (24.8622 + 24.8524) / 2
    mid_lng = (67.0282 + 67.0439) / 2

    # Active verified hazard directly on Route 0
    HazardService.create_hazard(
        db_session,
        title="Active Shahrah Flooding",
        description="Deep water on main carriageway",
        hazard_type="flooding",
        severity="critical",
        latitude=mid_lat,
        longitude=mid_lng,
        passability="impassable",
        is_simulated=True,
        verification_status="verified",
    )
    # Rejected hazard on Route 1 (must be ignored!)
    HazardService.create_hazard(
        db_session,
        title="False Alarm Report",
        description="Rejected duplicate report",
        hazard_type="road_blockage",
        severity="critical",
        latitude=24.8850,
        longitude=67.0350,
        is_simulated=False,
        verification_status="rejected",
    )

    def osrm_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "code": "Ok",
                "waypoints": [{"distance": 5.0}, {"distance": 5.0}],
                "routes": [
                    {
                        "distance": 3200.0,
                        "duration": 380.0,
                        "legs": [{"summary": "Direct Corridor"}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]],
                        },
                    },
                    {
                        "distance": 4400.0,
                        "duration": 460.0,
                        "legs": [{"summary": "Bypass Corridor"}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [
                                [67.0282, 24.8622],
                                [67.0350, 24.8850],
                                [67.0439, 24.8524],
                            ],
                        },
                    },
                ],
            },
        )

    offline_settings = test_settings.model_copy(update={"OPENAI_API_KEY": ""})
    osrm_client = OSRMClient(
        offline_settings,
        http_client=httpx.Client(transport=httpx.MockTransport(osrm_handler)),
    )
    deps = build_production_graph_dependencies(
        db=db_session,
        settings=offline_settings,
        geocoder=HybridKarachiGeocoder(offline_settings, enable_nominatim=False),
        routing_provider=osrm_client,
    )
    graph = build_saferoute_graph(deps)
    state = initial_state(
        thread_id="mod04-e2e-1",
        agent_run_id=str(uuid4()),
        workflow_mode="route_assessment",
        vehicle_profile="ambulance",
        origin_input="Empress Market",
        destination_input="JPMC",
    )
    outcome = invoke_or_resume_graph(graph, thread_id="mod04-e2e-1", state_input=state)
    assert outcome["status"] == "completed"

    final = outcome["state"]["final_response"]
    scored = final["scored_routes"]
    assert len(scored) == 2
    # Bypass Route 1 has 0 active hazards (rejected hazard was ignored) -> Rank 1
    assert scored[0]["route_index"] == 1
    assert scored[0]["risk_score"] == 0.0
    assert scored[0]["assessment_status"] == "no_reported_hazards_found"
    # Direct Route 0 hits the active DB flooding hazard -> Rank 2
    assert scored[1]["route_index"] == 0
    assert scored[1]["risk_score"] >= 60.0
    assert scored[1]["matched_hazards"][0]["intersects_route"] is True

