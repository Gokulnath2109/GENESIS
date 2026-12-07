from datetime import UTC, datetime

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_criticism.schemas.assessment import (
    ConsensusAnalysis,
    DownstreamCriticismPayload,
    FinalAssessment,
    HumanReviewDecision,
    ReviewerExecutionSummary,
)
from app.scientific_criticism.schemas.criticism import (
    AlternativeExplanationRecord,
    ArgumentRecord,
    CriticismRecord,
    DebateRoundRecord,
    RebuttalRecord,
)
from app.scientific_criticism.schemas.enums import (
    ReviewerRole,
    ReviewStatus,
    ReviewTargetType,
)


class ScientificReviewRecord(CamelModel):
    review_id: str
    title: str
    domain: str = "general_science"
    target_type: ReviewTargetType
    target_id: str
    hypothesis_ids: list[str] = Field(default_factory=list)
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    experiment_design_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    research_id: str | None = None

    status: ReviewStatus = ReviewStatus.CREATED
    version: int = 1
    selected_reviewers: list[ReviewerRole] = Field(default_factory=list)
    max_debate_rounds: int = 2
    objectives: list[str] = Field(default_factory=list)

    reviewer_summaries: list[ReviewerExecutionSummary] = Field(default_factory=list)
    criticisms: list[CriticismRecord] = Field(default_factory=list)
    arguments: list[ArgumentRecord] = Field(default_factory=list)
    rebuttals: list[RebuttalRecord] = Field(default_factory=list)
    debate_rounds: list[DebateRoundRecord] = Field(default_factory=list)
    alternative_explanations: list[AlternativeExplanationRecord] = Field(default_factory=list)

    consensus: ConsensusAnalysis | None = None
    final_assessment: FinalAssessment | None = None
    human_review: HumanReviewDecision = Field(default_factory=HumanReviewDecision)
    downstream: DownstreamCriticismPayload = Field(default_factory=DownstreamCriticismPayload)

    warnings: list[str] = Field(default_factory=list)
    audit_log: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
