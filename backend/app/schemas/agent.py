"""Pydantic v2 schemas for Agent Activity Center execution traces."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import WorkflowMode, WorkflowRunStatus


class AgentStepLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    step_order: int
    node_name: str
    execution_group: str | None
    status: str
    duration_ms: int | None
    input_summary_json: dict[str, Any]
    output_summary_json: dict[str, Any]
    error_message: str | None
    created_at: datetime


class AgentRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    thread_id: str
    workflow_mode: WorkflowMode
    status: WorkflowRunStatus
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class AgentRunDetailResponse(AgentRunSummary):
    input_payload_json: dict[str, Any]
    final_state_summary_json: dict[str, Any] | None
    steps: list[AgentStepLogResponse] = Field(default_factory=list)

