from pydantic import Field

from app.research_gaps.schemas.gap import ResearchGapCandidate
from app.schemas.api import CamelModel


class DiscoverGapsResponse(CamelModel):
    research_id: str | None = None
    research_question: str
    domain: str
    total_candidates: int
    returned_count: int
    warnings: list[str] = Field(default_factory=list)
    gaps: list[ResearchGapCandidate] = Field(default_factory=list)


class GapListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    gaps: list[ResearchGapCandidate] = Field(default_factory=list)
