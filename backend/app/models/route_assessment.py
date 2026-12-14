"""Route assessment request, candidate, and report ORM models."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Double, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.types import JSONBType, SpatialGeography
from app.models.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.agent_trace import AgentRun


class RouteAssessmentRequest(Base):
    """Tracks an origin-to-destination route assessment workflow and HITL status."""

    __tablename__ = "route_assessment_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True
    )
    origin_text: Mapped[str] = mapped_column(String(300), nullable=False)
    origin_lat: Mapped[float | None] = mapped_column(Double, nullable=True)
    origin_lng: Mapped[float | None] = mapped_column(Double, nullable=True)
    destination_text: Mapped[str] = mapped_column(String(300), nullable=False)
    destination_lat: Mapped[float | None] = mapped_column(Double, nullable=True)
    destination_lng: Mapped[float | None] = mapped_column(Double, nullable=True)
    vehicle_profile: Mapped[str] = mapped_column(
        String(30), nullable=False, default="passenger_car"
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="running", index=True)
    interrupt_payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    candidates: Mapped[list["RouteCandidate"]] = relationship(
        back_populates="assessment_request",
        cascade="all, delete-orphan",
        order_by="RouteCandidate.rank_order.asc()",
    )
    report: Mapped["RouteAssessmentReport | None"] = relationship(
        back_populates="assessment_request",
        cascade="all, delete-orphan",
        uselist=False,
    )
    agent_run: Mapped["AgentRun | None"] = relationship(foreign_keys=[agent_run_id])


class RouteCandidate(Base):
    """OSRM candidate route geometry with deterministic spatial risk scoring."""

    __tablename__ = "route_candidates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("route_assessment_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    route_index: Mapped[int] = mapped_column(Integer, nullable=False)
    rank_order: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_meters: Mapped[float] = mapped_column(Double, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Double, nullable=False)
    composite_cost: Mapped[float] = mapped_column(Double, nullable=False)
    geometry_geojson: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    geom: Mapped[str] = mapped_column(
        SpatialGeography(geometry_type="LINESTRING", srid=4326), nullable=False
    )
    risk_score: Mapped[float] = mapped_column(Double, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    assessment_status: Mapped[str] = mapped_column(String(40), nullable=False)
    matched_hazards_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONBType, nullable=False, default=list
    )
    explanation_summary: Mapped[str] = mapped_column(Text, nullable=False)

    assessment_request: Mapped["RouteAssessmentRequest"] = relationship(back_populates="candidates")


class RouteAssessmentReport(Base):
    """Final verified assessment dossier combining spatial findings and RAG citations."""

    __tablename__ = "route_assessment_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("route_assessment_requests.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    recommended_route_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("route_candidates.id", ondelete="SET NULL"), nullable=True
    )
    overall_status: Mapped[str] = mapped_column(String(40), nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    safety_recommendations_json: Mapped[list[str]] = mapped_column(
        JSONBType, nullable=False, default=list
    )
    rag_citations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONBType, nullable=False, default=list
    )
    verification_verdict: Mapped[str] = mapped_column(String(30), nullable=False)
    verification_warnings_json: Mapped[list[str]] = mapped_column(
        JSONBType, nullable=False, default=list
    )
    data_completeness_score: Mapped[float] = mapped_column(Double, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    assessment_request: Mapped["RouteAssessmentRequest"] = relationship(back_populates="report")
    recommended_route: Mapped["RouteCandidate | None"] = relationship(
        foreign_keys=[recommended_route_id]
    )

