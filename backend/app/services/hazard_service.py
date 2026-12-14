"""Database-backed Hazard Report service for CRUD, verification, and routing retrieval."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ResourceNotFoundError
from app.models.hazard import HazardReport, HazardVerificationEvent
from app.schemas.common import (
    HazardSeverity,
    HazardType,
    LifecycleStatus,
    VerificationStatus,
)
from app.services.geojson_utils import validate_wgs84_coordinates
from app.services.spatial_risk import ActiveHazardRecord


class HazardService:
    """Service layer for hazard persistence, filtering, verification, and spatial retrieval."""

    @staticmethod
    def get_active_hazards_for_routing(db: Session) -> list[ActiveHazardRecord]:
        """Retrieve all active, non-rejected hazards from PostgreSQL for route scoring."""
        rows = db.scalars(
            select(HazardReport).where(
                HazardReport.lifecycle_status == LifecycleStatus.ACTIVE.value,
                HazardReport.verification_status != VerificationStatus.REJECTED.value,
            )
        ).all()
        return [
            ActiveHazardRecord(
                id=row.id,
                title=row.title,
                hazard_type=row.hazard_type,
                severity=row.severity,
                verification_status=row.verification_status,
                latitude=row.latitude,
                longitude=row.longitude,
                passability=row.passability,
                is_simulated=row.is_simulated,
                reported_at=row.reported_at,
            )
            for row in rows
        ]

    @staticmethod
    def create_hazard(
        db: Session,
        *,
        title: str,
        description: str,
        hazard_type: str,
        severity: str,
        latitude: float,
        longitude: float,
        address_text: str | None = None,
        area_name: str | None = None,
        affected_lanes: str | None = None,
        passability: str | None = None,
        reporter_type: str = "driver",
        is_simulated: bool = False,
        confidence_score: float = 0.75,
        missing_fields: list[str] | None = None,
        verification_status: str = VerificationStatus.UNVERIFIED.value,
        agent_run_id: UUID | None = None,
    ) -> HazardReport:
        """Persist a new validated HazardReport with PostGIS/WKT point geometry."""
        lat, lng = validate_wgs84_coordinates(latitude, longitude)
        hazard = HazardReport(
            title=title[:200],
            description=description,
            hazard_type=hazard_type,
            severity=severity,
            verification_status=verification_status,
            lifecycle_status=LifecycleStatus.ACTIVE.value,
            latitude=lat,
            longitude=lng,
            geom=f"POINT({lng} {lat})",
            address_text=address_text,
            area_name=area_name,
            affected_lanes=affected_lanes,
            passability=passability,
            reporter_type=reporter_type,
            is_simulated=is_simulated,
            confidence_score=confidence_score,
            missing_fields_json=missing_fields or [],
            agent_run_id=agent_run_id,
        )
        db.add(hazard)
        db.commit()
        db.refresh(hazard)
        return hazard

    @staticmethod
    def list_hazards(
        db: Session,
        *,
        hazard_type: HazardType | None = None,
        severity: HazardSeverity | None = None,
        verification_status: VerificationStatus | None = None,
        lifecycle_status: LifecycleStatus | None = LifecycleStatus.ACTIVE,
        include_simulated: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[int, list[HazardReport]]:
        """Return total count and paginated HazardReport rows matching filters."""
        filters = []
        if hazard_type is not None:
            filters.append(HazardReport.hazard_type == hazard_type.value)
        if severity is not None:
            filters.append(HazardReport.severity == severity.value)
        if verification_status is not None:
            filters.append(HazardReport.verification_status == verification_status.value)
        if lifecycle_status is not None:
            filters.append(HazardReport.lifecycle_status == lifecycle_status.value)
        if not include_simulated:
            filters.append(HazardReport.is_simulated.is_(False))

        total = db.scalar(select(func.count()).select_from(HazardReport).where(*filters)) or 0
        items = list(
            db.scalars(
                select(HazardReport)
                .where(*filters)
                .order_by(HazardReport.reported_at.desc())
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return int(total), items

    @staticmethod
    def apply_verification_action(
        db: Session,
        *,
        hazard_id: UUID,
        action: str,
        actor: str,
        rationale: str | None = None,
    ) -> HazardReport:
        """Apply human verify/reject/resolve/reopen decision and log audit event."""
        hazard = db.get(HazardReport, hazard_id)
        if hazard is None:
            raise ResourceNotFoundError("HazardReport", str(hazard_id))

        prev = f"{hazard.verification_status}:{hazard.lifecycle_status}"
        if action == "verify":
            hazard.verification_status = VerificationStatus.VERIFIED.value
            hazard.verified_by = actor
            hazard.verified_at = datetime.now(UTC)
        elif action == "reject":
            hazard.verification_status = VerificationStatus.REJECTED.value
            hazard.verified_by = actor
            hazard.verified_at = datetime.now(UTC)
        elif action == "resolve":
            hazard.lifecycle_status = LifecycleStatus.RESOLVED.value
        elif action == "reopen":
            hazard.lifecycle_status = LifecycleStatus.ACTIVE.value

        new_state = f"{hazard.verification_status}:{hazard.lifecycle_status}"
        db.add(
            HazardVerificationEvent(
                hazard_id=hazard.id,
                previous_status=prev,
                new_status=new_state,
                actor=actor,
                rationale=rationale,
            )
        )
        db.commit()
        db.refresh(hazard)
        return hazard


