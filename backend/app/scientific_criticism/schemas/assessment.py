from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_criticism.schemas.criticism import (
    AlternativeExplanationRecord,
    CriticismRecord,
)
from app.scientific_criticism.schemas.enums import (
    ConsensusCategory,
    HumanReviewStatus,
    QualitativeRating,
    ReadinessRecommendation,
    ReviewerRole,
)


class DimensionAssessment(CamelModel):
    dimension: str
    rating: QualitativeRating
    rationale: str


class ConsensusAnalysis(CamelModel):
    category: ConsensusCategory
    areas_of_agreement: list[str] = Field(default_factory=list)
    areas_of_disagreement: list[str] = Field(default_factory=list)
    correlated_evidence_warnings: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Consensus reflects reviewer agreement on current artifacts, not experimental truth or validation."
    )


class FinalAssessment(CamelModel):
    readiness: ReadinessRecommendation
    dimension_assessments: list[DimensionAssessment] = Field(default_factory=list)
    critical_findings: list[str] = Field(default_factory=list)
    major_findings: list[str] = Field(default_factory=list)
    minor_findings: list[str] = Field(default_factory=list)
    resolved_criticism_ids: list[str] = Field(default_factory=list)
    unresolved_criticism_ids: list[str] = Field(default_factory=list)
    evidence_limitations: list[str] = Field(default_factory=list)
    recommended_revisions: list[str] = Field(default_factory=list)
    additional_work_required: list[str] = Field(default_factory=list)
    human_review_required: bool = True
    confidence_explanation: str


class HumanReviewDecision(CamelModel):
    status: HumanReviewStatus = HumanReviewStatus.NOT_REVIEWED
    reviewer_id: str | None = None
    reviewed_at: datetime | None = None
    comments: str | None = None
    accepted_criticism_ids: list[str] = Field(default_factory=list)
    rejected_criticism_ids: list[str] = Field(default_factory=list)


class DownstreamCriticismPayload(CamelModel):
    """Structured handoff payloads for Modules 12 (Validation) and 13 (Reporting)."""

    validation_handoff: dict[str, Any] = Field(default_factory=dict)
    reporting_handoff: dict[str, Any] = Field(default_factory=dict)


class ReviewerExecutionSummary(CamelModel):
    role: ReviewerRole
    succeeded: bool
    criticisms_count: int = 0
    arguments_count: int = 0
    error: str | None = None


class ReviewSynthesisSnapshot(CamelModel):
    consensus: ConsensusAnalysis
    final_assessment: FinalAssessment
    alternative_explanations: list[AlternativeExplanationRecord] = Field(default_factory=list)
    unresolved_criticisms: list[CriticismRecord] = Field(default_factory=list)
