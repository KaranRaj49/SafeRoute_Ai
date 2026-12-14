"""Incident intake, listing, and detail APIs backed by the existing hazard service."""

import logging
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_optional_rag_service
from app.core.config import Settings, get_settings
from app.core.exceptions import ResourceNotFoundError
from app.database.session import get_db
from app.models.agent_trace import AgentRun
from app.models.hazard import HazardReport
from app.rag.service import RagService
from app.schemas.common import (
    HazardSeverity,
    HazardType,
    HumanClarificationResumeRequest,
    LifecycleStatus,
    VerificationStatus,
)
from app.schemas.hazard import (
    HazardDetailResponse,
    HazardIntakeRequest,
    HazardIntakeResponse,
    HazardResponse,
    PaginatedHazardResponse,
)
from app.services.hazard_service import HazardService
from app.services.workflow_runtime import create_agent_run, invoke_workflow, update_agent_run

logger = logging.getLogger(__name__)
router = APIRouter(tags=["incidents"])


def _start_or_resume_intake(
    *,
    db: Session,
    settings: Settings,
    rag_service: RagService | None,
    payload: HazardIntakeRequest | None,
    run: AgentRun | None = None,
    resume: HumanClarificationResumeRequest | None = None,
) -> tuple[dict[str, Any], AgentRun]:
    if run is None:
        assert payload is not None
        thread_id = f"hr_{uuid4().hex}"
        input_data = payload.model_dump(mode="json")
        run = create_agent_run(
            db,
            thread_id=thread_id,
            workflow_mode="hazard_intake",
            payload=input_data,
        )
        coords = (
            {"lat": payload.latitude, "lng": payload.longitude}
            if payload.latitude is not None and payload.longitude is not None
            else None
        )
        result = invoke_workflow(
            db=db,
            settings=settings,
            rag_service=rag_service,
            thread_id=thread_id,
            run_id=run.id,
            workflow_mode="hazard_intake",
            raw_report_text=payload.description,
            hazard_location_text=payload.location_text,
            hazard_overrides={
                "title": payload.title,
                "hazard_type": payload.hazard_type.value if payload.hazard_type else None,
                "severity": payload.severity.value if payload.severity else None,
                "affected_lanes": payload.affected_lanes,
                "passability": payload.passability.value if payload.passability else None,
            },
            explicit_coordinates=coords,
        )
        return result, run

    assert resume is not None
    resume_data = resume.model_dump(mode="json", exclude_none=True)
    pending = run.final_state_summary_json or {}
    interrupt_data = pending.get("interrupt") or {}
    if resume.field is None and interrupt_data.get("field"):
        resume_data["field"] = interrupt_data["field"]
    result = invoke_workflow(
        db=db,
        settings=settings,
        rag_service=rag_service,
        thread_id=run.thread_id,
        run_id=run.id,
        workflow_mode="hazard_intake",
        resume_payload=resume_data,
    )
    return result, run


def _persist_intake_hazard(
    db: Session,
    *,
    run: AgentRun,
    source: dict[str, Any],
    state: dict[str, Any],
) -> HazardReport | None:
    detected = state.get("detected_hazard") or {}
    locations = state.get("verified_locations") or {}
    point = locations.get("hazard")
    verification = state.get("verification_result") or {}
    if not point or verification.get("verdict") == "blocked_insufficient_data":
        return None

    hazard_type = source.get("hazard_type") or detected.get("hazard_type")
    severity = source.get("severity") or detected.get("severity")
    if not hazard_type or not severity:
        return None
    return HazardService.create_hazard(
        db,
        title=source.get("title") or detected.get("title") or "Reported road hazard",
        description=source["description"],
        hazard_type=str(hazard_type),
        severity=str(severity),
        latitude=float(point["lat"]),
        longitude=float(point["lng"]),
        address_text=source.get("location_text") or point.get("label"),
        area_name=source.get("area_name"),
        affected_lanes=source.get("affected_lanes") or detected.get("affected_lanes"),
        passability=source.get("passability") or detected.get("passability"),
        reporter_type=source.get("reporter_type", "driver"),
        is_simulated=bool(source.get("is_simulated", False)),
        confidence_score=float(detected.get("confidence_score", 0.5)),
        missing_fields=list(detected.get("missing_fields", [])),
        agent_run_id=run.id,
    )


@router.post(
    "/api/incidents",
    response_model=HazardIntakeResponse,
    status_code=status.HTTP_201_CREATED,
    name="create_incident",
)
@router.post(
    "/api/v1/hazards/intake",
    response_model=HazardIntakeResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=True,
)
def create_incident(
    payload: HazardIntakeRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    rag_service: Annotated[RagService | None, Depends(get_optional_rag_service)],
) -> HazardIntakeResponse:
    """Run hazard detection and location verification, then persist verified intake."""
    result, run = _start_or_resume_intake(
        db=db, settings=settings, rag_service=rag_service, payload=payload
    )
    state = result.get("state") or {}
    if result["status"] == "waiting_human":
        summary = {"interrupt": result.get("interrupt"), "trace_count": len(state.get("trace_logs", []))}
        update_agent_run(db, run_id=run.id, status="waiting_human", final_state=summary)
        response.status_code = status.HTTP_202_ACCEPTED
        return HazardIntakeResponse(
            status="waiting_human",
            thread_id=run.thread_id,
            agent_run_id=run.id,
            interrupt=result.get("interrupt"),
        )

    try:
        hazard = _persist_intake_hazard(
            db,
            run=run,
            source=payload.model_dump(mode="json"),
            state=state,
        )
        update_agent_run(db, run_id=run.id, status="completed", final_state=state)
    except Exception as exc:
        db.rollback()
        update_agent_run(
            db,
            run_id=run.id,
            status="failed",
            error_message=f"Incident intake persistence failed ({type(exc).__name__}).",
        )
        raise
    return HazardIntakeResponse(
        status="completed",
        thread_id=run.thread_id,
        agent_run_id=run.id,
        hazard=HazardResponse.model_validate(hazard) if hazard else None,
    )


@router.post(
    "/api/incidents/{thread_id}/resume",
    response_model=HazardIntakeResponse,
    name="resume_incident_intake",
)
@router.post(
    "/api/v1/hazards/intake/{thread_id}/resume",
    response_model=HazardIntakeResponse,
)
def resume_incident_intake(
    thread_id: str,
    payload: HumanClarificationResumeRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    rag_service: Annotated[RagService | None, Depends(get_optional_rag_service)],
) -> HazardIntakeResponse:
    """Resume a paused hazard intake workflow with operator clarification."""
    run = db.scalar(select(AgentRun).where(AgentRun.thread_id == thread_id))
    if run is None or run.workflow_mode != "hazard_intake" or run.status != "waiting_human":
        raise ResourceNotFoundError("Paused hazard intake", thread_id)
    result, run = _start_or_resume_intake(
        db=db,
        settings=settings,
        rag_service=rag_service,
        payload=None,
        run=run,
        resume=payload,
    )
    state = result.get("state") or {}
    if result["status"] == "waiting_human":
        update_agent_run(
            db,
            run_id=run.id,
            status="waiting_human",
            final_state={"interrupt": result.get("interrupt"), "trace_count": len(state.get("trace_logs", []))},
        )
        response.status_code = status.HTTP_202_ACCEPTED
        return HazardIntakeResponse(
            status="waiting_human",
            thread_id=run.thread_id,
            agent_run_id=run.id,
            interrupt=result.get("interrupt"),
        )

    source = run.input_payload_json
    hazard = _persist_intake_hazard(db, run=run, source=source, state=state)
    update_agent_run(db, run_id=run.id, status="completed", final_state=state)
    return HazardIntakeResponse(
        status="completed",
        thread_id=run.thread_id,
        agent_run_id=run.id,
        hazard=HazardResponse.model_validate(hazard) if hazard else None,
    )


@router.get("/api/incidents", response_model=PaginatedHazardResponse)
@router.get("/api/v1/hazards", response_model=PaginatedHazardResponse)
def list_incidents(
    db: Annotated[Session, Depends(get_db)],
    hazard_type: HazardType | None = None,
    severity: HazardSeverity | None = None,
    verification_status: VerificationStatus | None = None,
    lifecycle_status: LifecycleStatus | None = LifecycleStatus.ACTIVE,
    include_simulated: bool = True,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> PaginatedHazardResponse:
    """List/filter incidents for operational map and management views."""
    total, items = HazardService.list_hazards(
        db,
        hazard_type=hazard_type,
        severity=severity,
        verification_status=verification_status,
        lifecycle_status=lifecycle_status,
        include_simulated=include_simulated,
        limit=limit,
        offset=offset,
    )
    return PaginatedHazardResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[HazardResponse.model_validate(item) for item in items],
    )


@router.get("/api/incidents/{hazard_id}", response_model=HazardDetailResponse)
@router.get("/api/v1/hazards/{hazard_id}", response_model=HazardDetailResponse)
def get_incident(
    hazard_id: UUID, db: Annotated[Session, Depends(get_db)]
) -> HazardDetailResponse:
    """Return an incident with its verification audit history."""
    hazard = db.scalar(
        select(HazardReport)
        .options(selectinload(HazardReport.verification_events))
        .where(HazardReport.id == hazard_id)
    )
    if hazard is None:
        raise ResourceNotFoundError("HazardReport", str(hazard_id))
    return HazardDetailResponse.model_validate(hazard)
