"""Shared LangGraph StateGraph schema and structured agent output models."""

import operator
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, Field

from app.schemas.common import AssessmentStatus, HazardSeverity, HazardType, PassabilityStatus


class StructuredHazardExtraction(BaseModel):
    """Structured output returned by Hazard Detection Agent."""

    title: str
    hazard_type: HazardType
    severity: HazardSeverity
    affected_lanes: str | None = None
    passability: PassabilityStatus = PassabilityStatus.UNKNOWN
    location_text_extracted: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    confidence_score: float = Field(ge=0.0, le=1.0)


class VerifiedPoint(BaseModel):
    """Validated geographical coordinate resolved deterministically."""

    label: str
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    confidence: float = Field(ge=0.0, le=1.0)
    within_karachi_bounds: bool = True


class LocationAmbiguity(BaseModel):
    """Disambiguation payload when geocoding returns 0 or ambiguous matches."""

    field: Literal["hazard", "origin", "destination"]
    query: str
    reason: str
    candidates: list[dict[str, Any]] = Field(default_factory=list)


class LocationVerificationOutput(BaseModel):
    """Structured output returned by Location Verification Agent."""

    resolved_locations: dict[str, VerifiedPoint] = Field(default_factory=dict)
    ambiguous: bool = False
    ambiguities: list[LocationAmbiguity] = Field(default_factory=list)
    out_of_bounds_warning: bool = False


class RagGuidanceOutput(BaseModel):
    """Structured output returned by RAG Road Knowledge Agent."""

    rag_sufficient: bool
    guidance_summary: str
    safety_recommendations: list[str] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    queries_executed: list[str] = Field(default_factory=list)


class RoutePlanningOutput(BaseModel):
    """Structured output returned by Route Planning Agent."""

    candidates: list[dict[str, Any]] = Field(default_factory=list)
    snap_warnings: list[str] = Field(default_factory=list)
    routing_error: str | None = None


class RiskAssessmentOutput(BaseModel):
    """Structured output returned by Risk Assessment Agent."""

    scored_routes: list[dict[str, Any]] = Field(default_factory=list)
    overall_status: AssessmentStatus
    recommended_route_index: int | None = None


class VerificationOutput(BaseModel):
    """Structured output returned by Verification Agent."""

    verdict: Literal["approved", "approved_with_caveats", "blocked_insufficient_data"]
    data_completeness_score: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)
    prohibited_claims_caught: int = 0
    executive_summary: str


class AgentTraceEntry(TypedDict):
    """Concise per-node execution trace entry for Agent Activity Center."""

    step_order: int
    node_name: str
    execution_group: str | None
    status: Literal["completed", "interrupted", "failed"]
    duration_ms: int
    output_summary: dict[str, Any]
    error_message: str | None


class SafeRouteState(TypedDict):
    """Shared LangGraph StateGraph state across Supervisor and 6 specialists."""

    # Identifiers & Mode
    thread_id: str
    agent_run_id: str
    workflow_mode: Literal["hazard_intake", "route_assessment"]
    vehicle_profile: Literal["passenger_car", "ambulance", "heavy_truck", "motorcycle"]

    # Raw User Inputs
    raw_report_text: str | None
    hazard_location_text: str | None
    hazard_overrides: dict[str, Any] | None
    origin_input: str | None
    destination_input: str | None
    explicit_coordinates: dict[str, Any] | None

    # Specialist Outputs
    detected_hazard: dict[str, Any] | None
    verified_locations: dict[str, Any] | None
    location_ambiguities: list[dict[str, Any]]
    rag_guidance: dict[str, Any] | None
    osrm_candidates: list[dict[str, Any]]
    snap_warnings: list[str]
    routing_error: str | None
    scored_routes: list[dict[str, Any]]
    overall_status: str | None
    verification_result: dict[str, Any] | None

    # Supervisor Control & Observability
    next_actions: list[str]
    retry_count: int
    completed_nodes: Annotated[list[str], operator.add]
    agent_errors: Annotated[list[dict[str, Any]], operator.add]
    trace_logs: Annotated[list[AgentTraceEntry], operator.add]
    human_clarification_needed: bool
    human_clarification_response: dict[str, Any] | None
    final_response: dict[str, Any] | None

