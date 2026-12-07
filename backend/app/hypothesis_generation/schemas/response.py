from pydantic import Field

from app.hypothesis_generation.schemas.hypothesis import (
    GapSuitabilityStatus,
    HypothesisRecord,
)
from app.schemas.api import CamelModel


class GapTransformationOutcome(CamelModel):
    gap_id: str
    suitability: GapSuitabilityStatus
    reason: str
    hypotheses_generated: int = 0


class GenerateHypothesesResponse(CamelModel):
    research_id: str | None = None
    research_question: str
    domain: str
    total_candidates: int
    returned_count: int
    gap_outcomes: list[GapTransformationOutcome] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    hypotheses: list[HypothesisRecord] = Field(default_factory=list)


class HypothesisListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    hypotheses: list[HypothesisRecord] = Field(default_factory=list)
