"""Shared domain enums, health response, and error envelope schemas."""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class HazardType(StrEnum):
    FLOODING = "flooding"
    ACCIDENT = "accident"
    ROAD_BLOCKAGE = "road_blockage"
    CONSTRUCTION = "construction"
    POTHOLE_DAMAGE = "pothole_damage"
    FALLEN_TREE = "fallen_tree"
    OTHER = "other"


class HazardSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    REJECTED = "rejected"
    NEEDS_CLARIFICATION = "needs_clarification"


class LifecycleStatus(StrEnum):
    ACTIVE = "active"
    RESOLVED = "resolved"
    EXPIRED = "expired"


class PassabilityStatus(StrEnum):
    PASSABLE_WITH_CAUTION = "passable_with_caution"
    BLOCKED_FOR_CARS = "blocked_for_cars"
    IMPASSABLE = "impassable"
    UNKNOWN = "unknown"


class ReporterType(StrEnum):
    DRIVER = "driver"
    EMERGENCY_TEAM = "emergency_team"
    OPERATOR = "operator"
    SYSTEM_SEED = "system_seed"


class VehicleProfile(StrEnum):
    PASSENGER_CAR = "passenger_car"
    AMBULANCE = "ambulance"
    HEAVY_TRUCK = "heavy_truck"
    MOTORCYCLE = "motorcycle"


class AssessmentStatus(StrEnum):
    REPORTED_HAZARD_DETECTED = "reported_hazard_detected"
    NO_REPORTED_HAZARDS_FOUND = "no_reported_hazards_found"
    INSUFFICIENT_INFORMATION = "insufficient_information"
    REQUIRES_HUMAN_VERIFICATION = "requires_human_verification"


class RiskLevel(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"
    UNDETERMINED = "undetermined"


class KnowledgeCategory(StrEnum):
    ROAD_SAFETY_GUIDELINES = "road_safety_guidelines"
    TRAFFIC_REGULATIONS = "traffic_regulations"
    FLOOD_SAFETY_GUIDELINES = "flood_safety_guidelines"
    EMERGENCY_RESPONSE_PROCEDURES = "emergency_response_procedures"
    ROAD_INFRASTRUCTURE_DOCS = "road_infrastructure_docs"
    EMERGENCY_VEHICLE_GUIDELINES = "emergency_vehicle_guidelines"


class WorkflowMode(StrEnum):
    HAZARD_INTAKE = "hazard_intake"
    ROUTE_ASSESSMENT = "route_assessment"


class WorkflowRunStatus(StrEnum):
    RUNNING = "running"
    WAITING_HUMAN = "waiting_human"
    COMPLETED = "completed"
    FAILED = "failed"


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class SubsystemStatus(BaseModel):
    status: Literal["ok", "degraded", "unavailable", "unconfigured"]
    detail: str | None = None


class HealthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["ok", "degraded"]
    app_name: str
    version: str
    environment: str
    subsystems: dict[str, SubsystemStatus]


class LocationCandidate(BaseModel):
    label: str
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    confidence: float = Field(ge=0.0, le=1.0)


class HumanClarificationResumeRequest(BaseModel):
    field: Literal["hazard", "origin", "destination"] | None = None
    selected_candidate: LocationCandidate | None = None
    custom_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    custom_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    clarification_text: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def custom_coordinate_pair_is_complete(self) -> "HumanClarificationResumeRequest":
        if (self.custom_lat is None) != (self.custom_lng is None):
            raise ValueError("custom_lat and custom_lng must be provided together")
        if not any((self.selected_candidate, self.custom_lat is not None, self.clarification_text)):
            raise ValueError("A selected candidate, coordinate pair, or clarification is required")
        return self

