import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now


def new_uuid() -> str:
    return str(uuid.uuid4())


class UserModel(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    institution: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default="researcher", nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ResearchProjectModel(Base, TimestampMixin):
    __tablename__ = "research_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    research_question: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    objectives: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_datasets: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    additional_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="draft", nullable=False, index=True)
    current_stage: Mapped[str] = mapped_column(String(200), default="Draft Saved", nullable=False)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    document_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    workflows: Mapped[list["ResearchWorkflowModel"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ResearchWorkflowModel(Base, TimestampMixin):
    __tablename__ = "research_workflows"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_workflow_idempotency"),
        Index("ix_workflows_project_status", "project_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("research_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    thread_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="queued", nullable=False, index=True)
    current_node: Mapped[str] = mapped_column(String(100), default="request_validation", nullable=False)
    planner_type: Mapped[str] = mapped_column(String(64), default="deterministic_baseline", nullable=False)
    plan_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    final_result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[ResearchProjectModel] = relationship(back_populates="workflows")
    tasks: Mapped[list["WorkflowTaskModel"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )


class WorkflowTaskModel(Base, TimestampMixin):
    __tablename__ = "workflow_tasks"
    __table_args__ = (Index("ix_tasks_workflow_status", "workflow_id", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("research_workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_capability: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    assigned_agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    dependencies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    workflow: Mapped[ResearchWorkflowModel] = relationship(back_populates="tasks")


class RegisteredAgentModel(Base, TimestampMixin):
    __tablename__ = "registered_agents"

    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    capabilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="0.1.0", nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allowed_tools: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    execution_limits: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AgentExecutionModel(Base, TimestampMixin):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflows.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_tasks.id", ondelete="CASCADE"), index=True
    )
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retry_attempt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)


class AgentMessageModel(Base):
    __tablename__ = "agent_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflows.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    sender_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    recipient_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    message_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class WorkflowEventModel(Base):
    __tablename__ = "workflow_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflows.id", ondelete="CASCADE"), index=True
    )
    research_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )


class HumanApprovalModel(Base, TimestampMixin):
    __tablename__ = "human_approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflows.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    reviewer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutionErrorModel(Base):
    __tablename__ = "execution_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflows.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_category: Mapped[str] = mapped_column(String(64), nullable=False)
    retryable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    backoff_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ResearchDocumentModel(Base, TimestampMixin):
    __tablename__ = "research_documents"
    __table_args__ = (
        Index("ix_documents_project_hash", "project_id", "file_hash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_paper_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    uploaded_by: Mapped[str] = mapped_column(String(255), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    extraction_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="uploaded", nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ResearchGapModel(Base, TimestampMixin):
    __tablename__ = "research_gaps"
    __table_args__ = (
        Index("ix_gaps_research_category", "research_id", "category"),
        Index("ix_gaps_domain_status", "domain", "validation_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    research_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    scientific_concepts: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    entity_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    paper_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supporting_evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    contradictory_evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    detection_method: Mapped[str] = mapped_column(String(100), nullable=False)
    detection_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    is_explicit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    confidence_level: Mapped[str] = mapped_column(String(20), nullable=False)
    importance_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    novelty_estimate: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_coverage_estimate: Mapped[float] = mapped_column(Float, nullable=False)
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(40), default="PROPOSED", nullable=False, index=True)
    validation_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    opportunities: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class HypothesisModel(Base, TimestampMixin):
    __tablename__ = "hypotheses"
    __table_args__ = (
        Index("ix_hypotheses_research_cat", "research_id", "category"),
        Index("ix_hypotheses_domain_status", "domain", "review_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    research_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    research_question: Mapped[str] = mapped_column(Text, nullable=False)
    source_gap_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    problem_description: Mapped[str] = mapped_column(Text, nullable=False)
    scientific_concepts: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    entity_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    paper_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    proposed_relationship: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_mechanism: Mapped[str | None] = mapped_column(Text, nullable=True)
    mechanism_is_speculative: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    variables: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    system_scope: Mapped[str] = mapped_column(Text, nullable=False)
    boundary_conditions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    null_alternative: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    expected_observations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    expected_direction: Mapped[str | None] = mapped_column(String(100), nullable=True)
    applicable_conditions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    falsification_criteria: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supporting_evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    contradictory_evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    mechanistic_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    assumptions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    alternative_explanations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    uncertainties: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    evaluation_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    quality_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quality_issues: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    review_status: Mapped[str] = mapped_column(String(40), default="GENERATED", nullable=False, index=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    version_history: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class ScientificAnalysisModel(Base, TimestampMixin):
    __tablename__ = "scientific_analyses"
    __table_args__ = (
        Index("ix_sci_analyses_hyp_status", "hypothesis_id", "status"),
        Index("ix_sci_analyses_research_status", "research_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    hypothesis_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("hypotheses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    research_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    analysis_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    variables: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    equations: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    assumptions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    symbolic_results: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    numerical_results: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    dimensional_checks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    statistical_results: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    uncertainty_results: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    sensitivity_results: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    constraint_checks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    derivation_steps: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    missing_parameters: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class ExperimentDesignModel(Base, TimestampMixin):
    __tablename__ = "experiment_designs"
    __table_args__ = (
        Index("ix_exp_designs_hyp_cat", "hypothesis_id", "category"),
        Index("ix_exp_designs_status_safety", "status", "safety_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    research_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    hypothesis_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("hypotheses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    feasibility_status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    safety_status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    execution_status: Mapped[str] = mapped_column(
        String(48), default="PROPOSED_NOT_EXECUTED", nullable=False
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SimulationModelRecord(Base, TimestampMixin):
    __tablename__ = "simulation_models"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    hypothesis_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("hypotheses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    experiment_design_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_designs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SimulationJobModel(Base, TimestampMixin):
    __tablename__ = "simulation_jobs"
    __table_args__ = (
        Index("ix_sim_jobs_hyp_status", "hypothesis_id", "status"),
        Index("ix_sim_jobs_exp_status", "experiment_design_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    model_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("simulation_models.id", ondelete="SET NULL"), nullable=True, index=True
    )
    hypothesis_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("hypotheses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    experiment_design_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_designs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    research_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    model_name: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    storage_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ScientificReviewModel(Base, TimestampMixin):
    __tablename__ = "scientific_reviews"
    __table_args__ = (
        Index("ix_sci_reviews_target", "target_type", "target_id"),
        Index("ix_sci_reviews_status_ready", "status", "readiness"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    research_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    target_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    readiness: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    human_review_status: Mapped[str] = mapped_column(
        String(48), default="NOT_REVIEWED", nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ScientificValidationModel(Base, TimestampMixin):
    __tablename__ = "scientific_validations"
    __table_args__ = (
        Index("ix_sci_val_target", "target_type", "target_id"),
        Index("ix_sci_val_status_rec", "status", "recommendation"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    research_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    recommendation: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    human_review_status: Mapped[str] = mapped_column(
        String(48), default="NOT_REVIEWED", nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    previous_validation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    superseded_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ScientificReportModel(Base, TimestampMixin):
    __tablename__ = "scientific_reports"
    __table_args__ = (
        Index("ix_sci_rep_cat_status", "category", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    research_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
