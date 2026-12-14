"""Hazard report and verification audit ORM models."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Double,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.types import JSONBType, SpatialGeography
from app.models.base import Base, TimestampMixin, utc_now

if TYPE_CHECKING:
    from app.models.agent_trace import AgentRun


class HazardReport(Base, TimestampMixin):
    """Road hazard report stored in PostgreSQL/PostGIS."""

    __tablename__ = "hazard_reports"
    __table_args__ = (
        Index(
            "ix_hazard_reports_status_composite",
            "lifecycle_status",
            "verification_status",
            "severity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    hazard_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="unverified", index=True
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", index=True
    )
    latitude: Mapped[float] = mapped_column(Double, nullable=False)
    longitude: Mapped[float] = mapped_column(Double, nullable=False)
    geom: Mapped[str] = mapped_column(
        SpatialGeography(geometry_type="POINT", srid=4326), nullable=False
    )
    address_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    area_name: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    affected_lanes: Mapped[str | None] = mapped_column(String(80), nullable=True)
    passability: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reporter_type: Mapped[str] = mapped_column(String(30), nullable=False, default="driver")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    confidence_score: Mapped[float] = mapped_column(Double, nullable=False, default=0.5)
    missing_fields_json: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True
    )
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    verification_events: Mapped[list["HazardVerificationEvent"]] = relationship(
        back_populates="hazard",
        cascade="all, delete-orphan",
        order_by="HazardVerificationEvent.created_at.desc()",
    )
    agent_run: Mapped["AgentRun | None"] = relationship(foreign_keys=[agent_run_id])


class HazardVerificationEvent(Base):
    """Immutable audit trail for human verification decisions on hazard reports."""

    __tablename__ = "hazard_verification_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hazard_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("hazard_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[str] = mapped_column(String(30), nullable=False)
    new_status: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    hazard: Mapped["HazardReport"] = relationship(back_populates="verification_events")

