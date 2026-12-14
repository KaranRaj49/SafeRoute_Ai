"""Independent unit tests for each of the 6 specialist agents + Supervisor."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.agents.hazard_agent import HazardDetectionAgent, HeuristicHazardExtractor
from app.agents.location_agent import LocationVerificationAgent
from app.agents.rag_agent import RagRoadKnowledgeAgent
from app.agents.risk_agent import RiskAssessmentAgent
from app.agents.route_agent import RoutePlanningAgent
from app.agents.supervisor import SupervisorAgent
from app.agents.verification_agent import VerificationAgent
from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError
from app.graph.workflow import initial_state
from app.rag.service import UNVERIFIED_GUIDANCE_MESSAGE, RagService
from app.rag.vector_store import ChromaVectorStoreManager
from app.schemas.common import AssessmentStatus, HazardType, KnowledgeCategory, VehicleProfile
from app.services.geocoding.base import GeocodeCandidate
from app.services.geocoding.hybrid import HybridKarachiGeocoder
from app.services.routing.base import OsrmRouteCandidate, OsrmRouteResult
from app.services.spatial_risk import ActiveHazardRecord
from tests.test_rag_pipeline import DeterministicKeywordEmbeddings, _build_pdf_bytes


class FakeRoutingProvider:
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    def get_routes(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        alternatives: int = 3,
    ) -> OsrmRouteResult:
        if self._fail:
            raise ExternalServiceUnavailableError("osrm", "OSRM unreachable")
        return OsrmRouteResult(
            candidates=[
                OsrmRouteCandidate(
                    route_index=0,
                    distance_meters=3500.0,
                    duration_seconds=420.0,
                    geometry_geojson={
                        "type": "LineString",
                        "coordinates": [[origin_lng, origin_lat], [dest_lng, dest_lat]],
                    },
                ),
                OsrmRouteCandidate(
                    route_index=1,
                    distance_meters=4300.0,
                    duration_seconds=510.0,
                    geometry_geojson={
                        "type": "LineString",
                        "coordinates": [
                            [origin_lng, origin_lat],
                            [origin_lng + 0.02, origin_lat + 0.02],
                            [dest_lng, dest_lat],
                        ],
                    },
                ),
            ],
            snap_warnings=[],
        )


def test_hazard_detection_agent_classifies_flooding(test_settings: Settings) -> None:
    agent = HazardDetectionAgent(test_settings, extractor=HeuristicHazardExtractor())
    res = agent.run("Heavy waterlogging and flooding near Nursery Flyover blocking lanes")
    assert res.hazard_type == HazardType.FLOODING
    assert res.severity.value in {"high", "critical"}
    assert 0.0 <= res.confidence_score <= 1.0


def test_location_verification_agent_gazetteer_and_ambiguity(test_settings: Settings) -> None:
    geocoder = HybridKarachiGeocoder(test_settings, enable_nominatim=False)
    agent = LocationVerificationAgent(geocoder)

    ok = agent.run(
        workflow_mode="route_assessment",
        origin_text="Empress Market",
        destination_text="JPMC",
    )
    assert ok.ambiguous is False
    assert "origin" in ok.resolved_locations
    assert "destination" in ok.resolved_locations
    assert ok.resolved_locations["origin"].within_karachi_bounds is True

    # Ambiguous geocoder double
    class AmbiguousGeocoder:
        def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
            return [
                GeocodeCandidate(label="Clifton A", lat=24.810, lng=67.030, confidence=0.82),
                GeocodeCandidate(label="Clifton B", lat=24.835, lng=67.055, confidence=0.80),
            ]

    amb_agent = LocationVerificationAgent(AmbiguousGeocoder())
    amb = amb_agent.run(workflow_mode="hazard_intake", hazard_location_text="Clifton")
    assert amb.ambiguous is True
    assert len(amb.ambiguities) == 1


def test_rag_road_knowledge_agent_real_chroma_and_empty_kb(
    tmp_path: Path, test_settings: Settings, db_session
) -> None:
    rag_settings = test_settings.model_copy(
        update={
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma_agent"),
            "UPLOAD_DIR": str(tmp_path / "uploads_agent"),
        }
    )
    vs = ChromaVectorStoreManager(rag_settings, DeterministicKeywordEmbeddings())
    rag_svc = RagService(settings=rag_settings, vector_store=vs)
    agent = RagRoadKnowledgeAgent(rag_svc)

    # Empty KB -> explicit unverified guidance
    empty_res = agent.run(vehicle_profile=VehicleProfile.AMBULANCE, hazard_type="flooding")
    assert empty_res.rag_sufficient is False
    assert empty_res.guidance_summary == UNVERIFIED_GUIDANCE_MESSAGE

    # Index real PDF -> verified citations returned
    pdf_bytes = _build_pdf_bytes(
        [
            (
                "Flooded road safety guidelines: avoid standing flood water deeper than 30 cm. "
                "Emergency ambulance siren protocol applies at urban junctions."
            )
        ]
    )
    rag_svc.upload_document(
        db=db_session,
        raw_bytes=pdf_bytes,
        filename="karachi_sop.pdf",
        title="Karachi Emergency & Flood SOP",
        category=KnowledgeCategory.FLOOD_SAFETY_GUIDELINES,
    )
    ok_res = agent.run(vehicle_profile=VehicleProfile.AMBULANCE, hazard_type="flooding")
    assert ok_res.rag_sufficient is True
    assert len(ok_res.citations) >= 1
    assert ok_res.citations[0]["filename"] == "karachi_sop.pdf"
    assert ok_res.citations[0]["page_number"] == 1


def test_route_planning_agent_handles_success_and_outage() -> None:
    ok_agent = RoutePlanningAgent(FakeRoutingProvider(fail=False))
    ok = ok_agent.run(origin_lat=24.8622, origin_lng=67.0282, dest_lat=24.8524, dest_lng=67.0439)
    assert ok.routing_error is None
    assert len(ok.candidates) == 2

    fail_agent = RoutePlanningAgent(FakeRoutingProvider(fail=True))
    fail = fail_agent.run(
        origin_lat=24.8622, origin_lng=67.0282, dest_lat=24.8524, dest_lng=67.0439
    )
    assert fail.candidates == []
    assert fail.routing_error is not None


def test_risk_assessment_agent_deterministic_ranking(test_settings: Settings) -> None:
    agent = RiskAssessmentAgent(test_settings)
    # Route 0 goes straight through (24.8622, 67.0282) -> (24.8524, 67.0439)
    # Hazard placed right on midpoint of Route 0
    mid_lat = (24.8622 + 24.8524) / 2
    mid_lng = (67.0282 + 67.0439) / 2
    hazards = [
        ActiveHazardRecord(
            id=uuid4(),
            title="Critical Flood Blockage",
            hazard_type="flooding",
            severity="critical",
            verification_status="verified",
            latitude=mid_lat,
            longitude=mid_lng,
            passability="impassable",
            is_simulated=True,
            reported_at=datetime.now(UTC),
        )
    ]
    candidates = [
        {
            "route_index": 0,
            "distance_meters": 3500.0,
            "duration_seconds": 420.0,
            "geometry_geojson": {
                "type": "LineString",
                "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]],
            },
        },
        {
            "route_index": 1,
            "distance_meters": 4500.0,
            "duration_seconds": 500.0,
            "geometry_geojson": {
                "type": "LineString",
                "coordinates": [[67.0282, 24.8622], [67.0800, 24.8900], [67.0439, 24.8524]],
            },
        },
    ]
    out = agent.run(
        osrm_candidates=candidates,
        active_hazards=hazards,
        vehicle_profile=VehicleProfile.AMBULANCE,
    )
    assert out.overall_status == AssessmentStatus.REPORTED_HAZARD_DETECTED
    # Detour Route 1 (no hazards) must rank #1 over flooded Route 0
    assert out.scored_routes[0]["route_index"] == 1
    assert out.scored_routes[0]["risk_score"] == 0.0
    assert out.scored_routes[0]["assessment_status"] == "no_reported_hazards_found"
    assert out.scored_routes[1]["route_index"] == 0
    assert out.scored_routes[1]["risk_score"] >= 60.0


def test_verification_agent_sanitizes_prohibited_safety_claims() -> None:
    agent = VerificationAgent()
    scored = [
        {
            "route_index": 0,
            "distance_meters": 3200.0,
            "risk_score": 0.0,
            "assessment_status": "no_reported_hazards_found",
            "matched_hazards": [{"is_simulated": True, "verification_status": "unverified"}],
            "explanation_summary": "This route is 100% safe and completely safe for travel.",
        }
    ]
    ver = agent.verify_route_assessment(
        verified_locations={"origin": {"lat": 24.8, "lng": 67.0}, "destination": {"lat": 24.9, "lng": 67.1}},
        scored_routes=scored,
        rag_guidance={"rag_sufficient": False},
        routing_error=None,
        snap_warnings=[],
        out_of_bounds_warning=False,
    )
    assert ver.prohibited_claims_caught == 2
    assert "100% safe" not in scored[0]["explanation_summary"].lower()
    assert "completely safe" not in scored[0]["explanation_summary"].lower()
    assert ver.verdict == "approved_with_caveats"


def test_supervisor_parallel_fanout_decision() -> None:
    st = initial_state(
        thread_id="t1",
        agent_run_id="r1",
        workflow_mode="route_assessment",
        origin_input="Saddar",
        destination_input="JPMC",
    )
    st["verified_locations"] = {
        "origin": {"lat": 24.8622, "lng": 67.0282},
        "destination": {"lat": 24.8524, "lng": 67.0439},
    }
    decision = SupervisorAgent.route_from_supervisor(st)
    assert isinstance(decision, list)
    assert {s.node for s in decision} == {"route_planning", "rag_knowledge"}
