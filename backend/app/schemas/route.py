"""Pydantic v2 schemas for route assessment requests, candidates, and reports."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import (
    AssessmentStatus,
    RiskLevel,
    VehicleProfile,
    WorkflowRunStatus,
)
from app.schemas.knowledge import RagCitation


class RouteAssessRequest(BaseModel):
    origin_text: str = Field(min_length=2, max_length=300)
    origin_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    origin_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    destination_text: str = Field(min_length=2, max_length=300)
    destination_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    destination_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    vehicle_profile: VehicleProfile = VehicleProfile.PASSENGER_CAR

    @model_validator(mode="after")
    def coordinate_pairs_are_complete(self) -> "RouteAssessRequest":
        if (self.origin_lat is None) != (self.origin_lng is None):
            raise ValueError("origin_lat and origin_lng must be provided together")
        if (self.destination_lat is None) != (self.destination_lng is None):
            raise ValueError("destination_lat and destination_lng must be provided together")
        return self


class ResolvedEndpoint(BaseModel):
    label: str
    lat: float
    lng: float


class MatchedHazardDetail(BaseModel):
    hazard_id: UUID
    title: str
    hazard_type: str
    severity: str
    verification_status: str
    is_simulated: bool
    distance_meters: float
    penalty_points: float


class RouteCandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    route_index: int
    rank_order: int
    distance_meters: float
    duration_seconds: float
    composite_cost: float
    geometry_geojson: dict[str, Any]
    risk_score: float
    risk_level: RiskLevel
    assessment_status: AssessmentStatus
    matched_hazards: list[MatchedHazardDetail] = Field(default_factory=list, alias="matched_hazards_json")
    explanation_summary: str


class RouteReportDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recommended_route_id: UUID | None
    overall_status: AssessmentStatus
    executive_summary: str
    safety_recommendations: list[str] = Field(
        default_factory=list, alias="safety_recommendations_json"
    )
    rag_citations: list[RagCitation] = Field(default_factory=list, alias="rag_citations_json")
    verification_verdict: str
    verification_warnings: list[str] = Field(
        default_factory=list, alias="verification_warnings_json"
    )
    data_completeness_score: float
    created_at: datetime


class RouteAssessmentResponse(BaseModel):
    assessment_id: UUID
    agent_run_id: UUID | None
    thread_id: str | None = None
    status: WorkflowRunStatus
    origin: ResolvedEndpoint | None = None
    destination: ResolvedEndpoint | None = None
    vehicle_profile: VehicleProfile
    overall_status: AssessmentStatus | None = None
    interrupt: dict[str, Any] | None = None
    candidates: list[RouteCandidateResponse] = Field(default_factory=list)
    report: RouteReportDetail | None = None

