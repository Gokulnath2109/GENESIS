from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    GapCategory,
    GapEvidenceItem,
)


class RawGapCandidate(BaseModel):
    title: str
    description: str
    category: GapCategory
    scientific_concepts: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    supporting_evidence: list[GapEvidenceItem] = Field(default_factory=list)
    contradictory_evidence: list[GapEvidenceItem] = Field(default_factory=list)
    detection_method: str
    detection_rationale: str
    is_explicit: bool = False
    specificity_hint: float = 65.0
    warnings: list[str] = Field(default_factory=list)


class BaseGapAnalyzer(ABC):
    """Abstract interface for deterministic scientific research gap analyzers."""

    analyzer_name: str
    supported_categories: list[GapCategory]

    @abstractmethod
    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        """Analyze available corpus evidence and return raw gap candidates."""
