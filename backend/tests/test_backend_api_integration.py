"""API integration tests for incident and route workflows plus requested aliases."""

from uuid import UUID

from fastapi import FastAPI
from sqlalchemy.orm import Session

from app.agents.hazard_agent import HazardDetectionAgent, HeuristicHazardExtractor
from app.agents.location_agent import LocationVerificationAgent
from app.agents.rag_agent import RagRoadKnowledgeAgent
from app.agents.risk_agent import RiskAssessmentAgent
from app.agents.route_agent import RoutePlanningAgent
from app.agents.verification_agent import VerificationAgent
from app.api.deps import get_optional_rag_service
from app.core.config import Settings
from app.graph.nodes import GraphDependencies
from app.models.agent_trace import AgentRun, AgentStepLog
from app.models.hazard import HazardReport
from app.services.geocoding.base import GeocodeCandidate
from app.services.hazard_service import HazardService
from app.services.routing.base import OsrmRouteCandidate, OsrmRouteResult


class _StaticGeocoder:
    def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
        return [GeocodeCandidate(label=query, lat=24.86, lng=67.00, confidence=0.99)]

    def reverse_geocode(self, lat: float, lng: float) -> str | None:
        return "Test location"


class _AmbiguousGeocoder(_StaticGeocoder):
    def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
        return [
            GeocodeCandidate(label=f"{query} east", lat=24.86, lng=67.00, confidence=0.91),
            GeocodeCandidate(label=f"{query} west", lat=24.88, lng=67.03, confidence=0.85),
        ]


class _StaticRouter:
    def get_routes(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        alternatives: int = 3,
    ) -> OsrmRouteResult:
        del alternatives
        route = OsrmRouteCandidate(
            route_index=0,
            distance_meters=1600.0,
            duration_seconds=240.0,
            geometry_geojson={
                "type": "LineString",
                "coordinates": [[origin_lng, origin_lat], [dest_lng, dest_lat]],
            },
        )
        return OsrmRouteResult(candidates=[route])


def _install_test_graph(
    monkeypatch,
    *,
    settings: Settings,
    db_session: Session,
    ambiguous_geocoder: bool = False,
) -> None:
    from app.services import workflow_runtime

    offline_settings = settings.model_copy(update={"OPENAI_API_KEY": ""})
    dependencies = GraphDependencies(
        hazard_agent=HazardDetectionAgent(
            offline_settings, extractor=HeuristicHazardExtractor()
        ),
        location_agent=LocationVerificationAgent(
            _AmbiguousGeocoder() if ambiguous_geocoder else _StaticGeocoder()
        ),
        rag_agent=RagRoadKnowledgeAgent(None),
        route_agent=RoutePlanningAgent(_StaticRouter()),
        risk_agent=RiskAssessmentAgent(offline_settings),
        verification_agent=VerificationAgent(),
        load_active_hazards=lambda: HazardService.get_active_hazards_for_routing(db_session),
    )
    monkeypatch.setattr(
        workflow_runtime,
        "build_production_graph_dependencies",
        lambda **_: dependencies,
    )


def test_incident_workflow_persists_hazard_and_agent_trace(
    client, app: FastAPI, test_settings: Settings, db_session: Session, monkeypatch
) -> None:
    _install_test_graph(monkeypatch, settings=test_settings, db_session=db_session)
    app.dependency_overrides[get_optional_rag_service] = lambda: None

    response = client.post(
        "/api/incidents",
        json={
            "description": "Flood water blocks one lane near the test crossing",
            "title": "Test crossing flooding",
            "hazard_type": "flooding",
            "severity": "high",
            "location_text": "Test crossing",
            "latitude": 24.86,
            "longitude": 67.0,
            "is_simulated": True,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    hazard_id = body["hazard"]["id"]
    run_id = body["agent_run_id"]
    assert body["hazard"]["is_simulated"] is True
    assert body["hazard"]["verification_status"] == "unverified"

    listed = client.get("/api/incidents")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    detail = client.get(f"/api/incidents/{hazard_id}")
    assert detail.status_code == 200
    assert detail.json()["verification_events"] == []

    run = client.get(f"/api/agents/{run_id}")
    assert run.status_code == 200
    assert run.json()["status"] == "completed"
    assert {step["node_name"] for step in run.json()["steps"]} >= {
        "hazard_detection",
        "location_verification",
        "verification",
    }
    assert db_session.query(HazardReport).count() == 1


def test_route_analysis_persists_deterministic_assessment_and_retrieves_it(
    client, app: FastAPI, test_settings: Settings, db_session: Session, monkeypatch
) -> None:
    _install_test_graph(monkeypatch, settings=test_settings, db_session=db_session)
    app.dependency_overrides[get_optional_rag_service] = lambda: None
    HazardService.create_hazard(
        db_session,
        title="Reported corridor flooding",
        description="Water reported at the route midpoint",
        hazard_type="flooding",
        severity="high",
        latitude=24.865,
        longitude=67.005,
        is_simulated=True,
        verification_status="verified",
    )

    result = client.post(
        "/api/routes/analyze",
        json={
            "origin_text": "Origin",
            "origin_lat": 24.86,
            "origin_lng": 67.0,
            "destination_text": "Destination",
            "destination_lat": 24.87,
            "destination_lng": 67.01,
            "vehicle_profile": "ambulance",
        },
    )
    assert result.status_code == 200, result.text
    body = result.json()
    assessment_id = body["assessment_id"]
    assert body["status"] == "completed"
    assert body["candidates"][0]["assessment_status"] == "reported_hazard_detected"
    assert len(body["candidates"][0]["matched_hazards"]) == 1
    assert body["report"]["verification_verdict"] == "approved_with_caveats"
    assert any("could not be verified" in warning for warning in body["report"]["verification_warnings"])

    retrieved = client.get(f"/api/routes/{assessment_id}")
    assert retrieved.status_code == 200
    assert retrieved.json()["assessment_id"] == assessment_id
    assert retrieved.json()["candidates"][0]["distance_meters"] == 1600.0
    run = client.get(f"/api/agents/{body['agent_run_id']}")
    assert run.status_code == 200
    assert run.json()["status"] == "completed"
    assert any(step["node_name"] == "risk_assessment" for step in run.json()["steps"])


def test_route_hitl_api_resumes_and_updates_agent_status(
    client, app: FastAPI, test_settings: Settings, db_session: Session, monkeypatch
) -> None:
    _install_test_graph(
        monkeypatch,
        settings=test_settings,
        db_session=db_session,
        ambiguous_geocoder=True,
    )
    app.dependency_overrides[get_optional_rag_service] = lambda: None
    paused = client.post(
        "/api/routes/analyze",
        json={
            "origin_text": "Ambiguous origin",
            "destination_text": "Destination",
            "destination_lat": 24.90,
            "destination_lng": 67.05,
            "vehicle_profile": "passenger_car",
        },
    )
    assert paused.status_code == 202, paused.text
    paused_body = paused.json()
    assert paused_body["status"] == "waiting_human"
    assert paused_body["interrupt"]["field"] == "origin"
    run_id = paused_body["agent_run_id"]
    thread_id = paused_body["thread_id"]
    assert client.get(f"/api/agents/{run_id}").json()["status"] == "waiting_human"

    resumed = client.post(
        f"/api/routes/analyze/{thread_id}/resume",
        json={
            "selected_candidate": {
                "label": "Confirmed origin",
                "lat": 24.86,
                "lng": 67.00,
                "confidence": 0.99,
            }
        },
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "completed"
    assert client.get(f"/api/agents/{run_id}").json()["status"] == "completed"


def test_e2e_nipa_flood_report_then_gulshan_to_shahrah_route_analysis(
    client, app: FastAPI, test_settings: Settings, db_session: Session, monkeypatch
) -> None:
    """Exercise the requested user scenario through both incident and route APIs."""
    from app.services import workflow_runtime

    locations = {
        "nipa chowrangi": GeocodeCandidate(
            label="Nipa Chowrangi", lat=24.914, lng=67.092, confidence=0.99
        ),
        "gulshan-e-iqbal": GeocodeCandidate(
            label="Gulshan-e-Iqbal", lat=24.921, lng=67.097, confidence=0.99
        ),
        "shahrah-e-faisal": GeocodeCandidate(
            label="Shahrah-e-Faisal", lat=24.875, lng=67.080, confidence=0.99
        ),
    }

    class ScenarioGeocoder:
        def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
            del city_hint
            candidate = locations[query.lower()]
            return [candidate]

        def reverse_geocode(self, lat: float, lng: float) -> str | None:
            return f"{lat:.4f}, {lng:.4f}"

    class ScenarioRouter:
        def get_routes(
            self,
            *,
            origin_lat: float,
            origin_lng: float,
            dest_lat: float,
            dest_lng: float,
            alternatives: int = 3,
        ) -> OsrmRouteResult:
            del alternatives
            return OsrmRouteResult(
                candidates=[
                    OsrmRouteCandidate(
                        route_index=0,
                        distance_meters=6100,
                        duration_seconds=780,
                        geometry_geojson={
                            "type": "LineString",
                            "coordinates": [
                                [origin_lng, origin_lat],
                                [67.092, 24.914],
                                [dest_lng, dest_lat],
                            ],
                        },
                    ),
                    OsrmRouteCandidate(
                        route_index=1,
                        distance_meters=7200,
                        duration_seconds=900,
                        geometry_geojson={
                            "type": "LineString",
                            "coordinates": [
                                [origin_lng, origin_lat],
                                [67.060, 24.910],
                                [67.060, 24.885],
                                [dest_lng, dest_lat],
                            ],
                        },
                    ),
                ]
            )

    offline_settings = test_settings.model_copy(update={"OPENAI_API_KEY": ""})
    dependencies = GraphDependencies(
        hazard_agent=HazardDetectionAgent(
            offline_settings, extractor=HeuristicHazardExtractor()
        ),
        location_agent=LocationVerificationAgent(ScenarioGeocoder()),
        rag_agent=RagRoadKnowledgeAgent(None),
        route_agent=RoutePlanningAgent(ScenarioRouter()),
        risk_agent=RiskAssessmentAgent(offline_settings),
        verification_agent=VerificationAgent(),
        load_active_hazards=lambda: HazardService.get_active_hazards_for_routing(db_session),
    )
    monkeypatch.setattr(
        workflow_runtime,
        "build_production_graph_dependencies",
        lambda **_: dependencies,
    )
    app.dependency_overrides[get_optional_rag_service] = lambda: None

    # Hazard intake portion of: "Report a flooded road near Nipa Chowrangi."
    report = client.post(
        "/api/incidents",
        json={
            "description": "Report a flooded road near Nipa Chowrangi.",
            "title": "Flooded road near Nipa Chowrangi",
            "hazard_type": "flooding",
            "severity": "high",
            "location_text": "Nipa Chowrangi",
            "is_simulated": True,
        },
    )
    assert report.status_code == 201, report.text
    hazard = report.json()["hazard"]
    assert hazard["is_simulated"] is True
    assert hazard["latitude"] == 24.914
    assert hazard["longitude"] == 67.092

    # Route-analysis portion of: "...travel from Gulshan-e-Iqbal to Shahrah-e-Faisal."
    analysis = client.post(
        "/api/routes/analyze",
        json={
            "origin_text": "Gulshan-e-Iqbal",
            "destination_text": "Shahrah-e-Faisal",
            "vehicle_profile": "passenger_car",
        },
    )
    assert analysis.status_code == 200, analysis.text
    response = analysis.json()
    assert response["status"] == "completed"
    assert len(response["candidates"]) == 2
    hazard_route = next(
        candidate
        for candidate in response["candidates"]
        if any(match["hazard_id"] == hazard["id"] for match in candidate["matched_hazards"])
    )
    assert hazard_route["assessment_status"] in {
        "reported_hazard_detected",
        "requires_human_verification",
    }
    assert hazard_route["matched_hazards"][0]["is_simulated"] is True
    assert any("could not be verified" in warning for warning in response["report"]["verification_warnings"])

    route_run_id = response["agent_run_id"]
    run = db_session.get(AgentRun, UUID(route_run_id))
    assert run is not None and run.status == "completed"
    traces = (
        db_session.query(AgentStepLog)
        .filter(AgentStepLog.agent_run_id == UUID(route_run_id))
        .all()
    )
    nodes = {trace.node_name for trace in traces}
    assert {
        "supervisor",
        "location_verification",
        "route_planning",
        "rag_knowledge",
        "risk_assessment",
        "verification",
    } <= nodes
    parallel_branches = {
        trace.node_name
        for trace in traces
        if trace.execution_group == "parallel_route_and_rag"
    }
    assert parallel_branches == {"route_planning", "rag_knowledge"}


def test_v1_route_alias_and_health_alias_are_registered(client) -> None:
    schema = client.get("/openapi.json").json()["paths"]
    assert "/api/health" in schema
    assert "/api/v1/health" in schema
    assert "/api/v1/routes/assess" in schema
    assert "/api/v1/hazards/intake" in schema
    assert "/api/documents/upload" in schema
    assert "/api/documents" in schema
    assert "/api/knowledge/search" in schema
    assert "/api/v1/agents/runs/{run_id}" in schema
    assert client.get("/api/health").status_code == 200
