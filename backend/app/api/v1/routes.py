"""Route analysis APIs integrating LangGraph, OSRM, RAG, and deterministic scoring."""

import logging
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Response, status
from shapely.geometry import shape
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_optional_rag_service
from app.core.config import Settings, get_settings
from app.core.exceptions import ResourceNotFoundError
from app.database.session import get_db
from app.models.agent_trace import AgentRun
from app.models.route_assessment import (
    RouteAssessmentReport,
    RouteAssessmentRequest,
    RouteCandidate,
)
from app.rag.service import RagService
from app.schemas.common import (
    AssessmentStatus,
    HumanClarificationResumeRequest,
    VehicleProfile,
    WorkflowRunStatus,
)
from app.schemas.route import (
    ResolvedEndpoint,
    RouteAssessmentResponse,
    RouteAssessRequest,
    RouteCandidateResponse,
    RouteReportDetail,
)
from app.services.workflow_runtime import create_agent_run, invoke_workflow, update_agent_run

logger = logging.getLogger(__name__)
router = APIRouter(tags=["routes"])


def _response_from_request(
    request: RouteAssessmentRequest,
    *,
    interrupt: dict[str, Any] | None = None,
) -> RouteAssessmentResponse:
    status_value = WorkflowRunStatus(request.status)
    origin = (
        ResolvedEndpoint(label=request.origin_text, lat=request.origin_lat, lng=request.origin_lng)
        if request.origin_lat is not None and request.origin_lng is not None
        else None
    )
    destination = (
        ResolvedEndpoint(
            label=request.destination_text,
            lat=request.destination_lat,
            lng=request.destination_lng,
        )
        if request.destination_lat is not None and request.destination_lng is not None
        else None
    )
    report = None
    overall_status = None
    if request.report is not None:
        report = RouteReportDetail.model_validate(request.report)
        overall_status = AssessmentStatus(request.report.overall_status)
    return RouteAssessmentResponse(
        assessment_id=request.id,
        agent_run_id=request.agent_run_id,
        thread_id=request.agent_run.thread_id if request.agent_run else None,
        status=status_value,
        origin=origin,
        destination=destination,
        vehicle_profile=VehicleProfile(request.vehicle_profile),
        overall_status=overall_status,
        interrupt=interrupt or request.interrupt_payload_json,
        candidates=[RouteCandidateResponse.model_validate(c) for c in request.candidates],
        report=report,
    )


def _persist_assessment(
    db: Session,
    *,
    request: RouteAssessmentRequest,
    state: dict[str, Any],
) -> RouteAssessmentRequest:
    locations = state.get("verified_locations") or {}
    origin = locations.get("origin") or {}
    destination = locations.get("destination") or {}
    if origin:
        request.origin_lat = float(origin["lat"])
        request.origin_lng = float(origin["lng"])
        request.origin_text = str(origin.get("label") or request.origin_text)[:300]
    if destination:
        request.destination_lat = float(destination["lat"])
        request.destination_lng = float(destination["lng"])
        request.destination_text = str(destination.get("label") or request.destination_text)[:300]

    scored_routes = state.get("scored_routes", [])
    candidate_rows: dict[int, RouteCandidate] = {}
    for item in scored_routes:
        geometry = item.get("geometry_geojson") or {}
        line = shape(geometry)
        if line.geom_type != "LineString" or line.is_empty or len(line.coords) < 2:
            raise ValueError("Risk assessment returned an invalid route geometry")
        row = RouteCandidate(
            assessment_request_id=request.id,
            route_index=int(item["route_index"]),
            rank_order=int(item["rank_order"]),
            distance_meters=float(item["distance_meters"]),
            duration_seconds=float(item["duration_seconds"]),
            composite_cost=float(item["composite_cost"]),
            geometry_geojson=geometry,
            geom=line.wkt,
            risk_score=float(item["risk_score"]),
            risk_level=str(item["risk_level"]),
            assessment_status=str(item["assessment_status"]),
            matched_hazards_json=list(item.get("matched_hazards", [])),
            explanation_summary=str(item.get("explanation_summary", "")),
        )
        db.add(row)
        db.flush()
        candidate_rows[row.route_index] = row

    verification = state.get("verification_result") or {}
    rag = state.get("rag_guidance") or {}
    overall_status = state.get("overall_status") or AssessmentStatus.INSUFFICIENT_INFORMATION.value
    recommended_index = next(
        (item["route_index"] for item in scored_routes if item.get("rank_order") == 1),
        None,
    )
    recommended = candidate_rows.get(recommended_index) if recommended_index is not None else None
    report = RouteAssessmentReport(
        assessment_request_id=request.id,
        recommended_route_id=recommended.id if recommended else None,
        overall_status=str(overall_status),
        executive_summary=str(
            verification.get("executive_summary")
            or "Insufficient information to complete route assessment."
        ),
        safety_recommendations_json=list(rag.get("safety_recommendations", [])),
        rag_citations_json=list(rag.get("citations", [])),
        verification_verdict=str(verification.get("verdict", "blocked_insufficient_data")),
        verification_warnings_json=list(verification.get("warnings", [])),
        data_completeness_score=float(verification.get("data_completeness_score", 0.0)),
    )
    db.add(report)
    request.status = "completed"
    request.interrupt_payload_json = None
    request.completed_at = datetime.now(UTC)
    db.commit()
    return db.scalar(
        select(RouteAssessmentRequest)
        .options(
            selectinload(RouteAssessmentRequest.candidates),
            selectinload(RouteAssessmentRequest.report),
            selectinload(RouteAssessmentRequest.agent_run),
        )
        .where(RouteAssessmentRequest.id == request.id)
    ) or request


def _run_route_workflow(
    *,
    db: Session,
    settings: Settings,
    rag_service: RagService | None,
    payload: RouteAssessRequest | None,
    run: AgentRun | None = None,
    request_row: RouteAssessmentRequest | None = None,
    resume: HumanClarificationResumeRequest | None = None,
) -> RouteAssessmentResponse:
    if run is None:
        assert payload is not None
        thread_id = f"rt_{uuid4().hex}"
        input_payload = payload.model_dump(mode="json")
        run = create_agent_run(
            db,
            thread_id=thread_id,
            workflow_mode="route_assessment",
            payload=input_payload,
        )
        request_row = RouteAssessmentRequest(
            agent_run_id=run.id,
            origin_text=payload.origin_text,
            origin_lat=payload.origin_lat,
            origin_lng=payload.origin_lng,
            destination_text=payload.destination_text,
            destination_lat=payload.destination_lat,
            destination_lng=payload.destination_lng,
            vehicle_profile=payload.vehicle_profile.value,
            status="running",
        )
        db.add(request_row)
        db.commit()
        db.refresh(request_row)
        coords = {
            key: value
            for key, value in {
                "origin_lat": payload.origin_lat,
                "origin_lng": payload.origin_lng,
                "destination_lat": payload.destination_lat,
                "destination_lng": payload.destination_lng,
            }.items()
            if value is not None
        }
        try:
            result = invoke_workflow(
                db=db,
                settings=settings,
                rag_service=rag_service,
                thread_id=thread_id,
                run_id=run.id,
                workflow_mode="route_assessment",
                origin_input=payload.origin_text,
                destination_input=payload.destination_text,
                vehicle_profile=payload.vehicle_profile.value,
                explicit_coordinates=coords,
            )
        except Exception:
            request_row.status = "failed"
            db.commit()
            raise
    else:
        assert request_row is not None and resume is not None
        resume_payload = resume.model_dump(mode="json", exclude_none=True)
        previous = run.final_state_summary_json or {}
        interrupt_data = previous.get("interrupt") or request_row.interrupt_payload_json or {}
        if resume.field is None and interrupt_data.get("field"):
            resume_payload["field"] = interrupt_data["field"]
        try:
            result = invoke_workflow(
                db=db,
                settings=settings,
                rag_service=rag_service,
                thread_id=run.thread_id,
                run_id=run.id,
                workflow_mode="route_assessment",
                resume_payload=resume_payload,
            )
        except Exception:
            request_row.status = "failed"
            db.commit()
            raise

    state = result.get("state") or {}
    if result["status"] == "waiting_human":
        request_row.status = "waiting_human"
        request_row.interrupt_payload_json = result.get("interrupt")
        db.commit()
        update_agent_run(
            db,
            run_id=run.id,
            status="waiting_human",
            final_state={
                "workflow_mode": "route_assessment",
                "interrupt": result.get("interrupt"),
                "trace_count": len(state.get("trace_logs", [])),
            },
        )
        return _response_from_request(request_row, interrupt=result.get("interrupt"))

    try:
        assert request_row is not None
        saved = _persist_assessment(db, request=request_row, state=state)
        update_agent_run(db, run_id=run.id, status="completed", final_state=state)
    except Exception as exc:
        db.rollback()
        request_row.status = "failed"
        db.commit()
        update_agent_run(
            db,
            run_id=run.id,
            status="failed",
            error_message=f"Route assessment persistence failed ({type(exc).__name__}).",
        )
        raise
    return _response_from_request(saved)


@router.post(
    "/api/routes/analyze",
    response_model=RouteAssessmentResponse,
    response_model_by_alias=False,
    name="analyze_route",
)
@router.post(
    "/api/v1/routes/assess",
    response_model=RouteAssessmentResponse,
    response_model_by_alias=False,
)
def analyze_route(
    payload: RouteAssessRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    rag_service: Annotated[RagService | None, Depends(get_optional_rag_service)],
) -> RouteAssessmentResponse:
    """Run route verification, parallel OSRM/RAG, deterministic risk scoring, and save report."""
    result = _run_route_workflow(
        db=db, settings=settings, rag_service=rag_service, payload=payload
    )
    if result.status == WorkflowRunStatus.WAITING_HUMAN:
        response.status_code = status.HTTP_202_ACCEPTED
    return result


@router.post(
    "/api/routes/analyze/{thread_id}/resume",
    response_model=RouteAssessmentResponse,
    response_model_by_alias=False,
    name="resume_route_analysis",
)
@router.post(
    "/api/v1/routes/assess/{thread_id}/resume",
    response_model=RouteAssessmentResponse,
    response_model_by_alias=False,
)
def resume_route_analysis(
    thread_id: str,
    payload: HumanClarificationResumeRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    rag_service: Annotated[RagService | None, Depends(get_optional_rag_service)],
) -> RouteAssessmentResponse:
    """Resume a paused route workflow after the operator clarifies a location."""
    run = db.scalar(select(AgentRun).where(AgentRun.thread_id == thread_id))
    if run is None or run.workflow_mode != "route_assessment" or run.status != "waiting_human":
        raise ResourceNotFoundError("Paused route assessment", thread_id)
    request_row = db.scalar(
        select(RouteAssessmentRequest)
        .where(RouteAssessmentRequest.agent_run_id == run.id)
        .options(selectinload(RouteAssessmentRequest.agent_run))
    )
    if request_row is None:
        raise ResourceNotFoundError("RouteAssessmentRequest", thread_id)
    result = _run_route_workflow(
        db=db,
        settings=settings,
        rag_service=rag_service,
        payload=None,
        run=run,
        request_row=request_row,
        resume=payload,
    )
    if result.status == WorkflowRunStatus.WAITING_HUMAN:
        response.status_code = status.HTTP_202_ACCEPTED
    return result


@router.get(
    "/api/routes/{assessment_id}",
    response_model=RouteAssessmentResponse,
    response_model_by_alias=False,
)
@router.get(
    "/api/v1/routes/assessments/{assessment_id}",
    response_model=RouteAssessmentResponse,
    response_model_by_alias=False,
)
def get_route_assessment(
    assessment_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> RouteAssessmentResponse:
    """Return a saved route assessment with candidates and verified evidence."""
    request_row = db.scalar(
        select(RouteAssessmentRequest)
        .where(RouteAssessmentRequest.id == assessment_id)
        .options(
            selectinload(RouteAssessmentRequest.candidates),
            selectinload(RouteAssessmentRequest.report),
            selectinload(RouteAssessmentRequest.agent_run),
        )
    )
    if request_row is None:
        raise ResourceNotFoundError("RouteAssessmentRequest", str(assessment_id))
    return _response_from_request(request_row)
