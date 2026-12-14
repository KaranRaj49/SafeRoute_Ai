"""Agent run status and execution trace endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ResourceNotFoundError
from app.database.session import get_db
from app.models.agent_trace import AgentRun
from app.schemas.agent import AgentRunDetailResponse, AgentRunSummary
from app.schemas.common import WorkflowMode, WorkflowRunStatus

router = APIRouter(tags=["agents"])


@router.get("/api/v1/agents/runs", response_model=list[AgentRunSummary])
def list_agent_runs(
    db: Annotated[Session, Depends(get_db)],
    workflow_mode: WorkflowMode | None = None,
    run_status: Annotated[WorkflowRunStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[AgentRun]:
    """List recent workflow runs with optional workflow/status filters."""
    query = select(AgentRun)
    if workflow_mode is not None:
        query = query.where(AgentRun.workflow_mode == workflow_mode.value)
    if run_status is not None:
        query = query.where(AgentRun.status == run_status.value)
    return list(db.scalars(query.order_by(AgentRun.started_at.desc()).limit(limit)).all())


@router.get("/api/agents/{run_id}", response_model=AgentRunDetailResponse)
@router.get("/api/v1/agents/runs/{run_id}", response_model=AgentRunDetailResponse)
def get_agent_run(
    run_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> AgentRunDetailResponse:
    """Return persisted workflow status and ordered specialist trace summaries."""
    run = db.scalar(
        select(AgentRun)
        .options(selectinload(AgentRun.steps))
        .where(AgentRun.id == run_id)
    )
    if run is None:
        raise ResourceNotFoundError("AgentRun", str(run_id))
    return AgentRunDetailResponse.model_validate(run)
