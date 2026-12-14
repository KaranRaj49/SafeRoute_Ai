"""Shared LangGraph invocation and database trace persistence for API workflows."""

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.graph.factory import build_production_graph_dependencies
from app.graph.workflow import build_saferoute_graph, initial_state, invoke_or_resume_graph
from app.models.agent_trace import AgentRun, AgentStepLog
from app.rag.service import RagService

# Shared across requests so an interrupt can be resumed by a later API call in this process.
# PostgreSQL checkpoint persistence is a separate deployment capability and is not installed.
_API_CHECKPOINTER = InMemorySaver()


def create_agent_run(
    db: Session,
    *,
    thread_id: str,
    workflow_mode: Literal["hazard_intake", "route_assessment"],
    payload: dict[str, Any],
) -> AgentRun:
    """Create and commit a running workflow record before invoking agents."""
    run = AgentRun(
        thread_id=thread_id,
        workflow_mode=workflow_mode,
        status="running",
        input_payload_json=payload,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def invoke_workflow(
    *,
    db: Session,
    settings: Settings,
    rag_service: RagService | None,
    thread_id: str,
    run_id: UUID,
    workflow_mode: Literal["hazard_intake", "route_assessment"],
    raw_report_text: str | None = None,
    hazard_location_text: str | None = None,
    hazard_overrides: dict[str, Any] | None = None,
    origin_input: str | None = None,
    destination_input: str | None = None,
    vehicle_profile: str = "passenger_car",
    explicit_coordinates: dict[str, Any] | None = None,
    resume_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the existing production graph, invoke it, and persist its trace entries."""
    dependencies = build_production_graph_dependencies(
        db=db,
        settings=settings,
        rag_service=rag_service,
    )
    graph = build_saferoute_graph(dependencies, checkpointer=_API_CHECKPOINTER)
    state_input = None
    if resume_payload is None:
        state_input = initial_state(
            thread_id=thread_id,
            agent_run_id=str(run_id),
            workflow_mode=workflow_mode,
            vehicle_profile=vehicle_profile,
            raw_report_text=raw_report_text,
            hazard_location_text=hazard_location_text,
            hazard_overrides=hazard_overrides,
            origin_input=origin_input,
            destination_input=destination_input,
            explicit_coordinates=explicit_coordinates,
        )
    try:
        result = invoke_or_resume_graph(
            graph,
            thread_id=thread_id,
            state_input=state_input,
            resume_payload=resume_payload,
        )
        state = result.get("state") or {}
        persist_trace_entries(db, run_id=run_id, entries=state.get("trace_logs", []))
        return result
    except Exception as exc:
        db.rollback()
        update_agent_run(
            db,
            run_id=run_id,
            status="failed",
            error_message=f"Workflow execution failed ({type(exc).__name__}).",
        )
        raise


def persist_trace_entries(
    db: Session,
    *,
    run_id: UUID,
    entries: list[dict[str, Any]],
) -> None:
    """Persist graph trace entries idempotently across HITL resume calls."""
    existing = db.scalars(
        select(AgentStepLog).where(AgentStepLog.agent_run_id == run_id)
    ).all()
    by_key = {
        (item.step_order, item.node_name, item.execution_group): item
        for item in existing
    }
    for entry in entries:
        key = (entry["step_order"], entry["node_name"], entry.get("execution_group"))
        record = by_key.get(key)
        if record is None:
            record = AgentStepLog(
                agent_run_id=run_id,
                step_order=entry["step_order"],
                node_name=entry["node_name"],
                execution_group=entry.get("execution_group"),
                status=entry["status"],
                duration_ms=entry.get("duration_ms"),
                input_summary_json={},
                output_summary_json=entry.get("output_summary", {}),
                error_message=entry.get("error_message"),
            )
            db.add(record)
            by_key[key] = record
        else:
            record.status = entry["status"]
            record.duration_ms = entry.get("duration_ms")
            record.output_summary_json = entry.get("output_summary", {})
            record.error_message = entry.get("error_message")
    db.commit()


def update_agent_run(
    db: Session,
    *,
    run_id: UUID,
    status: str,
    final_state: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> AgentRun:
    """Update execution status and safe summary without storing full graph state."""
    run = db.get(AgentRun, run_id)
    if run is None:
        raise RuntimeError(f"Agent run {run_id} disappeared during workflow execution")
    run.status = status
    run.error_message = error_message
    if final_state and "interrupt" in final_state:
        run.final_state_summary_json = final_state
    else:
        run.final_state_summary_json = _state_summary(final_state) if final_state else None
    run.finished_at = datetime.now(UTC) if status in {"completed", "failed"} else None
    db.commit()
    db.refresh(run)
    return run


def _state_summary(state: dict[str, Any]) -> dict[str, Any]:
    """Keep durable run summaries concise and avoid copying raw report/document text."""
    return {
        "workflow_mode": state.get("workflow_mode"),
        "overall_status": state.get("overall_status"),
        "scored_route_count": len(state.get("scored_routes", [])),
        "trace_count": len(state.get("trace_logs", [])),
        "verification": state.get("verification_result"),
    }
