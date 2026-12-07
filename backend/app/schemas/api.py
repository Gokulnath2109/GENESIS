from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class HealthResponse(CamelModel):
    status: str
    database_connected: bool
    orchestration_ready: bool
    mock_agent_mode: bool
    environment: str


class LoginRequest(CamelModel):
    email: EmailStr
    password: str = Field(min_length=8)


class RegisterRequest(CamelModel):
    full_name: str = Field(min_length=2)
    email: EmailStr
    institution: str | None = None
    password: str = Field(min_length=8)


class UserResponse(CamelModel):
    id: str
    email: str
    full_name: str
    institution: str | None = None
    role: str
    avatar_initials: str
    created_at: datetime


class AuthSessionResponse(CamelModel):
    access_token: str
    expires_at: datetime
    user: UserResponse


class CreateResearchProjectRequest(CamelModel):
    title: str = Field(min_length=5, max_length=200)
    research_question: str = Field(min_length=15, max_length=1000)
    domain: str = Field(min_length=2, max_length=100)
    objectives: list[str] = Field(min_length=1)
    description: str = Field(min_length=10, max_length=5000)
    keywords: list[str] = Field(default_factory=list)
    constraints: str | None = None
    preferred_datasets: list[str] = Field(default_factory=list)
    additional_instructions: str | None = None
    start_immediately: bool = False


class UpdateResearchProjectRequest(CamelModel):
    title: str | None = None
    research_question: str | None = None
    domain: str | None = None
    objectives: list[str] | None = None
    description: str | None = None
    keywords: list[str] | None = None
    constraints: str | None = None
    preferred_datasets: list[str] | None = None
    additional_instructions: str | None = None


class ResearchProjectResponse(CamelModel):
    id: str
    title: str
    research_question: str
    domain: str
    objectives: list[str]
    description: str
    keywords: list[str]
    constraints: str | None = None
    preferred_datasets: list[str]
    additional_instructions: str | None = None
    status: str
    current_stage: str
    progress_percent: int
    document_count: int
    active_agent_count: int = 0
    created_at: datetime
    updated_at: datetime


class StartWorkflowRequest(CamelModel):
    idempotency_key: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class WorkflowStartResponse(CamelModel):
    workflow_id: str
    project_id: str
    thread_id: str
    status: str
    planner_type: str


class WorkflowTaskResponse(CamelModel):
    id: str
    workflow_id: str
    name: str
    description: str
    required_capability: str
    assigned_agent_id: str | None = None
    dependencies: list[str]
    priority: int
    retry_count: int
    status: str
    error_message: str | None = None
    duration_ms: int | None = None


class WorkflowDetailResponse(CamelModel):
    id: str
    project_id: str
    thread_id: str
    status: str
    current_node: str
    planner_type: str
    error_message: str | None = None
    final_result: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    tasks: list[WorkflowTaskResponse] = Field(default_factory=list)


class HumanReviewRequest(CamelModel):
    decision: Literal["approve", "reject"]
    notes: str | None = None


class AgentWorkflowNodeResponse(CamelModel):
    id: str
    project_id: str
    name: str
    role: str
    responsibility: str
    current_task: str
    status: str
    dependencies: list[str]
    started_at: str | None = None
    completed_at: str | None = None
    duration_ms: int | None = None
    input_summary: str | None = None
    output_summary: str | None = None
    error_message: str | None = None
    position: dict[str, int]


class AgentWorkflowEdgeResponse(CamelModel):
    id: str
    source: str
    target: str
    label: str | None = None


class AgentWorkflowResponse(CamelModel):
    project_id: str
    project_title: str
    workflow_status: str
    nodes: list[AgentWorkflowNodeResponse]
    edges: list[AgentWorkflowEdgeResponse]
    last_updated_at: str
