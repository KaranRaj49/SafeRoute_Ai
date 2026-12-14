"""Agent 3: RAG Road Knowledge Agent — retrieves verified safety & regulatory guidance."""

from app.graph.state import RagGuidanceOutput
from app.rag.service import UNVERIFIED_GUIDANCE_MESSAGE, RagService
from app.schemas.common import KnowledgeCategory, VehicleProfile


class RagRoadKnowledgeAgent:
    """Specialist Agent 3: Queries the Road Safety Knowledge Base with strict citations."""

    def __init__(self, rag_service: RagService | None) -> None:
        self._rag_service = rag_service

    def run(
        self,
        *,
        vehicle_profile: VehicleProfile,
        hazard_type: str | None = None,
        route_context: str | None = None,
    ) -> RagGuidanceOutput:
        if self._rag_service is None:
            return RagGuidanceOutput(
                rag_sufficient=False,
                guidance_summary=UNVERIFIED_GUIDANCE_MESSAGE,
                safety_recommendations=[],
                citations=[],
                queries_executed=[],
            )

        queries: list[str] = []
        if hazard_type == "flooding":
            queries.append("flooded road water depth safety guidelines stalled vehicle")
        elif hazard_type in {"road_blockage", "accident", "construction"}:
            queries.append(f"{hazard_type.replace('_', ' ')} urban traffic detour safety procedures")

        if vehicle_profile == VehicleProfile.AMBULANCE:
            queries.append("emergency vehicle ambulance right of way urban response guidelines")
        elif vehicle_profile == VehicleProfile.HEAVY_TRUCK:
            queries.append("heavy vehicle bridge weight clearance road infrastructure guidelines")
        else:
            queries.append("urban road hazard driving safety braking visibility guidelines")

        if route_context:
            queries[0] = f"{queries[0]} {route_context[:80]}".strip()

        all_citations: dict[str, dict] = {}
        answers: list[str] = []
        category_hint = (
            KnowledgeCategory.FLOOD_SAFETY_GUIDELINES if hazard_type == "flooding" else None
        )

        for q in queries[:2]:
            res = self._rag_service.search_knowledge(query=q, category=category_hint, top_k=3)
            if res.rag_sufficient:
                answers.append(res.answer)
                for cit in res.citations:
                    all_citations[cit.chunk_id] = cit.model_dump(mode="json")

        if not all_citations:
            return RagGuidanceOutput(
                rag_sufficient=False,
                guidance_summary=UNVERIFIED_GUIDANCE_MESSAGE,
                safety_recommendations=[],
                citations=[],
                queries_executed=queries[:2],
            )

        return RagGuidanceOutput(
            rag_sufficient=True,
            guidance_summary=" ".join(answers),
            safety_recommendations=answers,
            citations=list(all_citations.values()),
            queries_executed=queries[:2],
        )

