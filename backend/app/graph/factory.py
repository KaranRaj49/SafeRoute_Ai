"""Factory wiring real geographical, RAG, and DB services into LangGraph."""

from sqlalchemy.orm import Session

from app.agents.hazard_agent import HazardDetectionAgent
from app.agents.location_agent import LocationVerificationAgent
from app.agents.rag_agent import RagRoadKnowledgeAgent
from app.agents.risk_agent import RiskAssessmentAgent
from app.agents.route_agent import RoutePlanningAgent
from app.agents.verification_agent import VerificationAgent
from app.core.config import Settings
from app.graph.nodes import GraphDependencies
from app.rag.service import RagService
from app.services.geocoding.base import GeocodingProvider
from app.services.geocoding.hybrid import HybridKarachiGeocoder
from app.services.hazard_service import HazardService
from app.services.routing.base import RoutingProvider
from app.services.routing.osrm_client import OSRMClient


def build_production_graph_dependencies(
    *,
    db: Session,
    settings: Settings,
    rag_service: RagService | None = None,
    geocoder: GeocodingProvider | None = None,
    routing_provider: RoutingProvider | None = None,
) -> GraphDependencies:
    """Wire real PostgreSQL, OSRM, Geocoder, SpatialRiskEngine, and RAG into LangGraph."""
    geo = geocoder or HybridKarachiGeocoder(settings)
    router = routing_provider or OSRMClient(settings)
    return GraphDependencies(
        hazard_agent=HazardDetectionAgent(settings),
        location_agent=LocationVerificationAgent(geo),
        rag_agent=RagRoadKnowledgeAgent(rag_service),
        route_agent=RoutePlanningAgent(router),
        risk_agent=RiskAssessmentAgent(settings),
        verification_agent=VerificationAgent(),
        load_active_hazards=lambda: HazardService.get_active_hazards_for_routing(db),
    )

