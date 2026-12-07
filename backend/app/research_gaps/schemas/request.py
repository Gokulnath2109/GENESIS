from pydantic import Field

from app.research_gaps.schemas.gap import GapCategory, GapValidationStatus
from app.schemas.api import CamelModel


class DiscoverGapsRequest(CamelModel):
    research_id: str | None = None
    research_question: str = Field(min_length=10, max_length=1000)
    domain: str = Field(min_length=2, max_length=100)
    keywords: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    year_from: int | None = Field(default=None, ge=1800, le=2100)
    year_to: int | None = Field(default=None, ge=1800, le=2100)
    categories: list[GapCategory] | None = None
    min_confidence: float = Field(default=0.0, ge=0.0, le=100.0)
    max_results: int = Field(default=20, ge=1, le=100)


class UpdateGapValidationRequest(CamelModel):
    status: GapValidationStatus
    explanation: str | None = Field(default=None, max_length=1000)
