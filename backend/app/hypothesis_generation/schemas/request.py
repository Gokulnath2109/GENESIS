from pydantic import Field

from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisReviewStatus,
)
from app.schemas.api import CamelModel


class GenerateHypothesesRequest(CamelModel):
    research_id: str | None = None
    research_question: str = Field(min_length=10, max_length=1000)
    domain: str = Field(min_length=2, max_length=100)
    gap_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    categories: list[HypothesisCategory] | None = None
    max_candidates: int = Field(default=10, ge=1, le=50)
    min_quality_score: float = Field(default=0.0, ge=0.0, le=100.0)
    constraints: str | None = Field(default=None, max_length=1000)


class ReviewHypothesisRequest(CamelModel):
    status: HypothesisReviewStatus
    notes: str | None = Field(default=None, max_length=1000)


class RefineHypothesisRequest(CamelModel):
    statement: str | None = Field(default=None, min_length=15, max_length=1500)
    clarify_scope: str | None = Field(default=None, max_length=500)
    additional_falsification_criterion: str | None = Field(default=None, max_length=500)
    refinement_reason: str = Field(default="Improve specificity and falsifiability", max_length=500)
