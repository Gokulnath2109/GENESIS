from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.api import CamelModel


class GapCategory(StrEnum):
    EXPLICIT_RESEARCH_GAP = "EXPLICIT_RESEARCH_GAP"
    THEMATIC_GAP = "THEMATIC_GAP"
    METHODOLOGICAL_GAP = "METHODOLOGICAL_GAP"
    TEMPORAL_GAP = "TEMPORAL_GAP"
    CONTRADICTION_GAP = "CONTRADICTION_GAP"
    POPULATION_CONTEXT_GAP = "POPULATION_CONTEXT_GAP"
    EVIDENCE_GAP = "EVIDENCE_GAP"
    REPRODUCIBILITY_GAP = "REPRODUCIBILITY_GAP"


class ConfidenceLevel(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"


class GapValidationStatus(StrEnum):
    PROPOSED = "PROPOSED"
    NEEDS_MORE_EVIDENCE = "NEEDS_MORE_EVIDENCE"
    UNDER_REVIEW = "UNDER_REVIEW"
    SUPPORTED = "SUPPORTED"
    REJECTED = "REJECTED"


class EvidenceRole(StrEnum):
    SUPPORTING = "supporting"
    CONTRADICTING = "contradicting"
    CONTEXTUAL = "contextual"


class GapEvidenceItem(CamelModel):
    """Traceable scientific evidence item linked to a paper, document, claim, or KG element."""

    source_type: str
    paper_id: str | None = None
    document_id: str | None = None
    claim_id: str | None = None
    evidence_id: str | None = None
    kg_node_id: str | None = None
    kg_relationship_id: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    page_number: int | None = None
    section_name: str | None = None
    text_excerpt: str | None = None
    character_start: int | None = None
    character_end: int | None = None
    publication_year: int | None = None
    role: EvidenceRole = EvidenceRole.SUPPORTING
    rationale: str
    reliability_note: str | None = None


class ScoreBreakdown(CamelModel):
    """Explainable deterministic breakdown of gap confidence and importance factors."""

    evidence_strength: float = Field(ge=0.0, le=100.0)
    independent_source_count: int = Field(ge=0)
    evidence_quality: float = Field(ge=0.0, le=100.0)
    contradictory_penalty: float = Field(ge=0.0, le=100.0)
    research_coverage: float = Field(ge=0.0, le=100.0)
    source_diversity: float = Field(ge=0.0, le=100.0)
    recency_factor: float = Field(ge=0.0, le=100.0)
    specificity_factor: float = Field(ge=0.0, le=100.0)
    explicit_vs_inferred_bonus: float = Field(ge=0.0, le=100.0)
    corpus_completeness: float = Field(ge=0.0, le=100.0)
    formula_explanation: str


class ResearchOpportunity(CamelModel):
    """Structured downstream research direction suitable for Module 07 (Hypothesis Engine)."""

    opportunity_id: str
    title: str
    research_question: str
    problem_description: str
    scientific_concepts: list[str] = Field(default_factory=list)
    related_entities: list[str] = Field(default_factory=list)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    potential_direction: str
    needed_evidence: str
    suggested_literature_searches: list[str] = Field(default_factory=list)
    potential_investigation: str
    limitations: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


class ResearchGapCandidate(CamelModel):
    gap_id: str
    research_id: str | None = None
    title: str
    description: str
    category: GapCategory
    domain: str
    scientific_concepts: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    supporting_evidence: list[GapEvidenceItem] = Field(default_factory=list)
    contradictory_evidence: list[GapEvidenceItem] = Field(default_factory=list)
    detection_method: str
    detection_rationale: str
    is_explicit: bool = False
    confidence_score: float = Field(ge=0.0, le=100.0)
    confidence_level: ConfidenceLevel
    importance_score: float = Field(ge=0.0, le=100.0)
    novelty_estimate: float = Field(ge=0.0, le=100.0)
    evidence_coverage_estimate: float = Field(ge=0.0, le=100.0)
    score_breakdown: ScoreBreakdown
    validation_status: GapValidationStatus = GapValidationStatus.PROPOSED
    validation_explanation: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    opportunities: list[ResearchOpportunity] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AnalysisCorpusContext(BaseModel):
    """Internal typed context passed to all Module 06 gap analyzers."""

    research_id: str | None = None
    research_question: str
    domain: str
    keywords: list[str] = Field(default_factory=list)
    papers: list[dict] = Field(default_factory=list)
    extractions: list[dict] = Field(default_factory=list)
    entities: list[dict] = Field(default_factory=list)
    assertions: list[dict] = Field(default_factory=list)
    contradictions: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
