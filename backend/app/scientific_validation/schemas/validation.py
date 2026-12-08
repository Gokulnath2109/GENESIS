from datetime import UTC, datetime
from typing import Any

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_validation.schemas.enums import (
    EvidenceStrength,
    FailureSeverity,
    HumanValidationStatus,
    OverallRecommendation,
    ReproducibilityStatus,
    ValidationLevel,
    ValidationRunStatus,
    ValidationStatus,
    ValidationTargetType,
)


class ValidationEvidenceRef(CamelModel):
    source_type: str
    source_id: str
    support_role: str = "supporting"  # supporting | contradictory | contextual | missing
    excerpt: str | None = None


class ScientificClaimInput(CamelModel):
    claim_id: str
    text: str = Field(min_length=3, max_length=2000)
    source_type: str = "paper"
    source_id: str | None = None
    claimed_effect: str | None = None
    evidence_refs: list[ValidationEvidenceRef] = Field(default_factory=list)


class StatisticalDataInput(CamelModel):
    method: str
    x: list[float]
    y: list[float] | None = None
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    reported_p_value: float | None = None
    reported_effect_size: float | None = None


class CriterionResult(CamelModel):
    result_id: str
    validation_id: str
    target_type: ValidationTargetType
    target_id: str
    level: ValidationLevel
    criterion_id: str
    criterion_name: str
    status: ValidationStatus
    severity: FailureSeverity = FailureSeverity.MODERATE
    summary: str
    explanation: str
    method: str
    input_references: list[str] = Field(default_factory=list)
    evidence_references: list[ValidationEvidenceRef] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ValidationAssessment(CamelModel):
    total_criteria: int
    passed_count: int
    failed_count: int
    partial_count: int
    inconclusive_count: int
    not_run_count: int
    needs_human_review_count: int
    blocked_count: int
    evidence_strength: EvidenceStrength = EvidenceStrength.INSUFFICIENT_EVIDENCE
    reproducibility_status: ReproducibilityStatus = ReproducibilityStatus.NOT_ASSESSED
    blocking_issues: list[str] = Field(default_factory=list)
    major_issues: list[str] = Field(default_factory=list)
    minor_issues: list[str] = Field(default_factory=list)
    evidence_limitations: list[str] = Field(default_factory=list)
    overall_recommendation: OverallRecommendation
    decision_rationale: str
    scope_statement: str


class HumanValidationDecision(CamelModel):
    status: HumanValidationStatus = HumanValidationStatus.NOT_REVIEWED
    reviewer_id: str | None = None
    reviewed_at: datetime | None = None
    comments: str | None = None


class DownstreamValidationPayload(CamelModel):
    """Structured handoff payloads for Modules 13 (Reporting), 14 (Memory), and 16 (Benchmarking)."""

    reporting_handoff: dict[str, Any] = Field(default_factory=dict)
    memory_handoff: dict[str, Any] = Field(default_factory=dict)
    benchmarking_handoff: dict[str, Any] = Field(default_factory=dict)


class ValidationRunRecord(CamelModel):
    validation_id: str
    target_type: ValidationTargetType
    target_id: str
    hypothesis_ids: list[str] = Field(default_factory=list)
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    experiment_design_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    review_ids: list[str] = Field(default_factory=list)
    research_id: str | None = None

    scope: str = "Scoped validation of supplied scientific artifacts."
    requested_levels: list[ValidationLevel] = Field(default_factory=list)
    status: ValidationRunStatus = ValidationRunStatus.CREATED
    version: int = 1
    previous_validation_id: str | None = None
    superseded_by: str | None = None

    claims: list[ScientificClaimInput] = Field(default_factory=list)
    statistical_inputs: list[StatisticalDataInput] = Field(default_factory=list)
    experimental_observations: dict[str, list[float]] | None = None

    results: list[CriterionResult] = Field(default_factory=list)
    assessment: ValidationAssessment | None = None
    human_review: HumanValidationDecision = Field(default_factory=HumanValidationDecision)
    downstream: DownstreamValidationPayload = Field(default_factory=DownstreamValidationPayload)

    warnings: list[str] = Field(default_factory=list)
    audit_log: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
