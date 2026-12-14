"""Agent 4: Route Planning Agent — retrieves real OSRM candidate routes."""

from app.core.exceptions import ExternalServiceUnavailableError
from app.graph.state import RoutePlanningOutput
from app.services.routing.base import RoutingProvider


class RoutePlanningAgent:
    """Specialist Agent 4: Deterministic OSRM route retrieval (never invents routes)."""

    def __init__(self, routing_provider: RoutingProvider) -> None:
        self._routing_provider = routing_provider

    def run(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        alternatives: int = 3,
    ) -> RoutePlanningOutput:
        try:
            result = self._routing_provider.get_routes(
                origin_lat=origin_lat,
                origin_lng=origin_lng,
                dest_lat=dest_lat,
                dest_lng=dest_lng,
                alternatives=alternatives,
            )
            return RoutePlanningOutput(
                candidates=[c.model_dump() for c in result.candidates],
                snap_warnings=result.snap_warnings,
                routing_error=None,
            )
        except ExternalServiceUnavailableError as exc:
            return RoutePlanningOutput(
                candidates=[],
                snap_warnings=[],
                routing_error=exc.message,
            )

