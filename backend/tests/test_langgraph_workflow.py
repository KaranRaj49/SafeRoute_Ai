"""Full-graph LangGraph Supervisor tests (parallelism, HITL interrupt/resume, failures)."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.agents.hazard_agent import HazardDetectionAgent, HeuristicHazardExtractor
from app.agents.location_agent import LocationVerificationAgent
from app.agents.rag_agent import RagRoadKnowledgeAgent
from app.agents.risk_agent import RiskAssessmentAgent
from app.agents.route_agent import RoutePlanningAgent
from app.agents.verification_agent import VerificationAgent
from app.core.config import Settings
from app.graph.nodes import GraphDependencies
from app.graph.workflow import build_saferoute_graph, initial_state, invoke_or_resume_graph
from app.rag.service import RagService
from app.rag.vector_store import ChromaVectorStoreManager
from app.schemas.common import KnowledgeCategory
from app.services.geocoding.base import GeocodeCandidate
from app.services.geocoding.hybrid import HybridKarachiGeocoder
from app.services.spatial_risk import ActiveHazardRecord
from tests.test_agents_individual import FakeRoutingProvider
from tests.test_rag_pipeline import DeterministicKeywordEmbeddings, _build_pdf_bytes


def _build_deps(
    settings: Settings,
    *,
    rag_service: RagService | None = None,
    routing_fail: bool = False,
    geocoder=None,
    hazards: list[ActiveHazardRecord] | None = None,
) -> GraphDependencies:
    geo = geocoder or HybridKarachiGeocoder(settings, enable_nominatim=False)
    offline_settings = settings.model_copy(update={"OPENAI_API_KEY": ""})
    return GraphDependencies(
        hazard_agent=HazardDetectionAgent(offline_settings, extractor=HeuristicHazardExtractor()),
        location_agent=LocationVerificationAgent(geo),
        rag_agent=RagRoadKnowledgeAgent(rag_service),
        route_agent=RoutePlanningAgent(FakeRoutingProvider(fail=routing_fail)),
        risk_agent=RiskAssessmentAgent(offline_settings),
        verification_agent=VerificationAgent(),
        load_active_hazards=lambda: hazards or [],
    )


def test_full_graph_route_assessment_parallel_and_cited(
    tmp_path: Path, test_settings: Settings, db_session
) -> None:
    rag_settings = test_settings.model_copy(
        update={
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma_wf"),
            "UPLOAD_DIR": str(tmp_path / "uploads_wf"),
        }
    )
    vs = ChromaVectorStoreManager(rag_settings, DeterministicKeywordEmbeddings())
    rag_svc = RagService(settings=rag_settings, vector_store=vs)
    rag_svc.upload_document(
        db=db_session,
        raw_bytes=_build_pdf_bytes(
            ["Emergency vehicle ambulance right-of-way and urban hazard braking rules."]
        ),
        filename="ambulance_ops.pdf",
        title="Ambulance Ops Manual",
        category=KnowledgeCategory.EMERGENCY_VEHICLE_GUIDELINES,
    )

    mid_lat = (24.8622 + 24.8524) / 2
    mid_lng = (67.0282 + 67.0439) / 2
    hazards = [
        ActiveHazardRecord(
            id=uuid4(),
            title="Saddar Corridor Flooding",
            hazard_type="flooding",
            severity="high",
            verification_status="verified",
            latitude=mid_lat,
            longitude=mid_lng,
            passability="blocked_for_cars",
            is_simulated=True,
            reported_at=datetime.now(UTC),
        )
    ]

    graph = build_saferoute_graph(_build_deps(test_settings, rag_service=rag_svc, hazards=hazards))
    state = initial_state(
        thread_id="wf-route-1",
        agent_run_id=str(uuid4()),
        workflow_mode="route_assessment",
        vehicle_profile="ambulance",
        origin_input="Empress Market",
        destination_input="JPMC",
    )
    outcome = invoke_or_resume_graph(graph, thread_id="wf-route-1", state_input=state)
    assert outcome["status"] == "completed"

    final = outcome["state"]["final_response"]
    assert final["overall_status"] == "reported_hazard_detected"
    assert final["scored_routes"][0]["route_index"] == 1
    assert final["rag_guidance"]["rag_sufficient"] is True
    assert final["rag_guidance"]["citations"][0]["filename"] == "ambulance_ops.pdf"

    # Verify parallel execution group was tracked in trace_logs
    traces = outcome["state"]["trace_logs"]
    parallel_nodes = {t["node_name"] for t in traces if t["execution_group"] == "parallel_route_and_rag"}
    assert parallel_nodes == {"route_planning", "rag_knowledge"}


def test_full_graph_hazard_intake_hitl_interrupt_and_resume(test_settings: Settings) -> None:
    class AmbiguousOnceGeocoder:
        def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
            return [
                GeocodeCandidate(label="Clifton Block 2", lat=24.815, lng=67.025, confidence=0.82),
                GeocodeCandidate(label="Clifton Block 8", lat=24.835, lng=67.045, confidence=0.80),
            ]

    graph = build_saferoute_graph(
        _build_deps(test_settings, geocoder=AmbiguousOnceGeocoder())
    )
    state = initial_state(
        thread_id="wf-hitl-1",
        agent_run_id=str(uuid4()),
        workflow_mode="hazard_intake",
        raw_report_text="Road blockage near Clifton roundabout",
    )

    paused = invoke_or_resume_graph(graph, thread_id="wf-hitl-1", state_input=state)
    assert paused["status"] == "waiting_human"
    assert paused["interrupt"]["type"] == "location_disambiguation"
    assert len(paused["interrupt"]["candidates"]) == 2

    resumed = invoke_or_resume_graph(
        graph,
        thread_id="wf-hitl-1",
        resume_payload={
            "selected_candidate": {
                "label": "Clifton Block 2",
                "lat": 24.815,
                "lng": 67.025,
            }
        },
    )
    assert resumed["status"] == "completed"
    final = resumed["state"]["final_response"]
    assert final["verified_locations"]["hazard"]["lat"] == 24.815
    assert final["verification"]["verdict"] == "approved"


def test_full_graph_osrm_outage_returns_insufficient_information(test_settings: Settings) -> None:
    graph = build_saferoute_graph(_build_deps(test_settings, routing_fail=True))
    state = initial_state(
        thread_id="wf-osrm-down",
        agent_run_id=str(uuid4()),
        workflow_mode="route_assessment",
        origin_input="Empress Market",
        destination_input="JPMC",
    )
    outcome = invoke_or_resume_graph(graph, thread_id="wf-osrm-down", state_input=state)
    assert outcome["status"] == "completed"
    final = outcome["state"]["final_response"]
    assert final["overall_status"] == "insufficient_information"
    assert final["scored_routes"] == []
    assert final["verification"]["verdict"] == "blocked_insufficient_data"

