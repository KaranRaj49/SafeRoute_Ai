"""Pydantic v2 schemas for hazard reports and verification audit events."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import (
    HazardSeverity,
    HazardType,
    LifecycleStatus,
    PassabilityStatus,
    ReporterType,
    VerificationStatus,
)


class HazardIntakeRequest(BaseModel):
    description: str = Field(min_length=5, max_length=2000)
    title: str | None = Field(default=None, max_length=200)
    hazard_type: HazardType | None = None
    severity: HazardSeverity | None = None
    location_text: str | None = Field(default=None, max_length=300)
    area_name: str | None = Field(default=None, max_length=120)
    affected_lanes: str | None = Field(default=None, max_length=80)
    passability: PassabilityStatus | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    reporter_type: ReporterType = ReporterType.DRIVER
    is_simulated: bool = False

    @model_validator(mode="after")
    def coordinate_pair_is_complete(self) -> "HazardIntakeRequest":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be provided together")
        return self


class HazardVerificationActionRequest(BaseModel):
    action: Literal["verify", "reject", "resolve", "reopen"]
    actor: str = Field(min_length=2, max_length=100)
    rationale: str | None = Field(default=None, max_length=1000)


class HazardVerificationEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    hazard_id: UUID
    previous_status: str
    new_status: str
    actor: str
    rationale: str | None
    created_at: datetime


class HazardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str
    hazard_type: HazardType
    severity: HazardSeverity
    verification_status: VerificationStatus
    lifecycle_status: LifecycleStatus
    latitude: float
    longitude: float
    address_text: str | None
    area_name: str | None
    affected_lanes: str | None
    passability: str | None
    reporter_type: str
    is_simulated: bool
    confidence_score: float
    missing_fields_json: list[str]
    agent_run_id: UUID | None
    reported_at: datetime
    expires_at: datetime | None
    verified_by: str | None
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class HazardDetailResponse(HazardResponse):
    verification_events: list[HazardVerificationEventResponse] = Field(default_factory=list)


class PaginatedHazardResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[HazardResponse]


class HazardIntakeResponse(BaseModel):
    status: Literal["completed", "waiting_human", "failed"]
    thread_id: str
    agent_run_id: UUID
    interrupt: dict[str, Any] | None = None
    hazard: HazardResponse | None = None

