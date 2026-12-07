from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_criticism.schemas.criticism import EvidenceReference
from app.scientific_criticism.schemas.enums import (
    HumanReviewStatus,
    ReviewerRole,
    ReviewTargetType,
)


class CreateReviewRequest(CamelModel):
    target_type: ReviewTargetType
    target_id: str = Field(min_length=1)
    hypothesis_ids: list[str] = Field(default_factory=list)
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    experiment_design_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    research_id: str | None = None
    domain: str = "general_science"
    title: str | None = None
    selected_reviewers: list[ReviewerRole] = Field(default_factory=list)
    objectives: list[str] = Field(default_factory=list)
    max_debate_rounds: int = Field(default=2, ge=1, le=3)
    auto_run: bool = False


class AddRebuttalRequest(CamelModel):
    response_summary: str = Field(min_length=5, max_length=2000)
    addressed_points: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceReference] = Field(default_factory=list)
    target_references: list[str] = Field(default_factory=list)


class HumanReviewDecisionRequest(CamelModel):
    status: HumanReviewStatus
    comments: str | None = None
    accepted_criticism_ids: list[str] = Field(default_factory=list)
    rejected_criticism_ids: list[str] = Field(default_factory=list)


class ReassessReviewRequest(CamelModel):
    reason: str = Field(min_length=3, max_length=500)
    max_debate_rounds: int | None = Field(default=None, ge=1, le=3)
