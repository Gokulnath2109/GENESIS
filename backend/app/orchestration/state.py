from enum import StrEnum
from typing import Any, TypedDict

from pydantic import BaseModel, Field

from app.agents.schemas import AgentCapability


class TaskStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    BLOCKED = "blocked"
    REQUIRES_REVIEW = "requires_review"


class RetryPolicy(BaseModel):
    max_retries: int = 2
    initial_backoff_seconds: float = 0.2
    backoff_multiplier: float = 2.0


class PlannedTask(BaseModel):
    task_id: str
    name: str
    description: str
    required_capability: AgentCapability
    assigned_agent_id: str | None = None
    dependencies: list[str] = Field(default_factory=list)
    priority: int = 1
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] | None = None
    expected_output_schema: str = "AgentTaskOutput"
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    retry_count: int = 0
    status: TaskStatus = TaskStatus.PENDING
    error_message: str | None = None
    duration_ms: int | None = None
    started_at: str | None = None
    completed_at: str | None = None


class WorkflowState(TypedDict, total=False):
    workflow_id: str
    research_id: str
    research_title: str
    research_question: str
    domain: str
    objectives: list[str]
    constraints: str | None
    parameters: dict[str, Any]
    status: str
    current_node: str
    tasks: dict[str, dict[str, Any]]
    ready_task_ids: list[str]
    selected_agents: dict[str, str]
    results: dict[str, Any]
    pending_approval: dict[str, Any] | None
    approval_decision: str | None
    cancelled: bool
    error_message: str | None
