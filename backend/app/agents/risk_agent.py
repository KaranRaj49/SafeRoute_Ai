"""Agent 5: Risk Assessment Agent — deterministic Shapely scoring + locked explanation."""

from typing import Any, Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr

from app.core.config import Settings
from app.graph.state import RiskAssessmentOutput
from app.schemas.common import AssessmentStatus, VehicleProfile
from app.services.routing.base import OsrmRouteCandidate
from app.services.spatial_risk import ActiveHazardRecord, ScoredCandidateResult, SpatialRiskEngine


class RouteExplanationBatch(BaseModel):
    """Structured LLM explanation wrapper locked to deterministic route indices."""

    explanations_by_route_index: dict[int, str] = Field(default_factory=dict)


class RiskExplanationSynthesizer(Protocol):
    """Protocol for generating concise explanations from locked deterministic scores."""

    def explain(self, scored: list[ScoredCandidateResult]) -> dict[int, str]: ...


class OpenAIRiskExplainer:
    """Summarizes locked deterministic spatial results without altering scores."""

    def __init__(self, settings: Settings) -> None:
        self._llm = ChatOpenAI(
            model=settings.OPENAI_CHAT_MODEL,
            api_key=SecretStr(settings.OPENAI_API_KEY),
            temperature=0.0,
        ).with_structured_output(RouteExplanationBatch)

    def explain(self, scored: list[ScoredCandidateResult]) -> dict[int, str]:
        payload = [
            {
                "route_index": r.route_index,
                "rank_order": r.rank_order,
                "distance_km": round(r.distance_meters / 1000.0, 2),
                "risk_score": r.risk_score,
                "assessment_status": r.assessment_status.value,
                "matched_hazards": r.matched_hazards,
            }
            for r in scored
        ]
        system_prompt = (
            "You are the SafeRoute AI Risk Assessment Explainer.\n"
            "Summarize each candidate route in 1-2 factual sentences using ONLY the locked "
            "deterministic JSON numbers provided. NEVER invent distances, coordinates, or claim "
            "a route is 'completely safe', '100% safe', or 'guaranteed safe'."
        )
        res = self._llm.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=str(payload))]
        )
        parsed = (
            res
            if isinstance(res, RouteExplanationBatch)
            else RouteExplanationBatch.model_validate(res)
        )
        return parsed.explanations_by_route_index


class RiskAssessmentAgent:
    """Specialist Agent 5: Two-stage deterministic spatial scoring + factual explanation."""

    def __init__(
        self,
        settings: Settings,
        explainer: RiskExplanationSynthesizer | None = None,
    ) -> None:
        if explainer is not None:
            self._explainer: RiskExplanationSynthesizer | None = explainer
        elif settings.OPENAI_API_KEY and settings.OPENAI_API_KEY != "sk-replace-with-your-key":
            self._explainer = OpenAIRiskExplainer(settings)
        else:
            self._explainer = None

    def run(
        self,
        *,
        osrm_candidates: list[dict[str, Any]],
        active_hazards: list[ActiveHazardRecord],
        vehicle_profile: VehicleProfile,
    ) -> RiskAssessmentOutput:
        if not osrm_candidates:
            return RiskAssessmentOutput(
                scored_routes=[],
                overall_status=AssessmentStatus.INSUFFICIENT_INFORMATION,
                recommended_route_index=None,
            )

        candidates = [OsrmRouteCandidate.model_validate(c) for c in osrm_candidates]
        # Stage A: 100% Deterministic Shapely/UTM spatial math
        scored = SpatialRiskEngine.evaluate_routes(
            candidates=candidates,
            hazards=active_hazards,
            vehicle_profile=vehicle_profile,
        )
        if not scored:
            return RiskAssessmentOutput(
                scored_routes=[],
                overall_status=AssessmentStatus.INSUFFICIENT_INFORMATION,
                recommended_route_index=None,
            )

        # Stage B: Optional LLM explanation synthesis (cannot alter scores or rankings)
        llm_explanations: dict[int, str] = {}
        if self._explainer is not None:
            try:
                llm_explanations = self._explainer.explain(scored)
            except Exception:  # noqa: BLE001 - deterministic fallback summary preserves safety
                llm_explanations = {}

        scored_dicts: list[dict[str, Any]] = []
        for r in scored:
            explanation = llm_explanations.get(r.route_index) or r.deterministic_summary
            scored_dicts.append(
                {
                    "route_index": r.route_index,
                    "rank_order": r.rank_order,
                    "distance_meters": r.distance_meters,
                    "duration_seconds": r.duration_seconds,
                    "composite_cost": r.composite_cost,
                    "geometry_geojson": r.geometry_geojson,
                    "risk_score": r.risk_score,
                    "risk_level": r.risk_level.value,
                    "assessment_status": r.assessment_status.value,
                    "matched_hazards": r.matched_hazards,
                    "explanation_summary": explanation,
                }
            )

        statuses = {r.assessment_status for r in scored}
        if AssessmentStatus.REQUIRES_HUMAN_VERIFICATION in statuses:
            overall = AssessmentStatus.REQUIRES_HUMAN_VERIFICATION
        elif AssessmentStatus.REPORTED_HAZARD_DETECTED in statuses:
            overall = AssessmentStatus.REPORTED_HAZARD_DETECTED
        else:
            overall = AssessmentStatus.NO_REPORTED_HAZARDS_FOUND

        return RiskAssessmentOutput(
            scored_routes=scored_dicts,
            overall_status=overall,
            recommended_route_index=scored[0].route_index,
        )
