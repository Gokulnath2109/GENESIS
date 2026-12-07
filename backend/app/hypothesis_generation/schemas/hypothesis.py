from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.hypothesis_generation.schemas.evidence import HypothesisEvidenceItem
from app.schemas.api import CamelModel


class HypothesisCategory(StrEnum):
    CAUSAL = "CAUSAL"
    CORRELATIONAL = "CORRELATIONAL"
    MECHANISTIC = "MECHANISTIC"
    COMPARATIVE = "COMPARATIVE"
    PREDICTIVE = "PREDICTIVE"
    METHODOLOGICAL = "METHODOLOGICAL"
    BOUNDARY_CONDITION = "BOUNDARY_CONDITION"
    CONTRADICTION_BASED = "CONTRADICTION_BASED"


class HypothesisReviewStatus(StrEnum):
    GENERATED = "GENERATED"
    NEEDS_MORE_EVIDENCE = "NEEDS_MORE_EVIDENCE"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVISION = "NEEDS_REVISION"
    SUPERSEDED = "SUPERSEDED"


class GapSuitabilityStatus(StrEnum):
    SUITABLE = "SUITABLE"
    INSUFFICIENT_CONTEXT = "INSUFFICIENT_CONTEXT"
    NEEDS_MORE_EVIDENCE = "NEEDS_MORE_EVIDENCE"
    NOT_HYPOTHESIS_SUITABLE = "NOT_HYPOTHESIS_SUITABLE"


class HypothesisVariable(CamelModel):
    name: str
    role: Literal[
        "independent",
        "dependent",
        "control",
        "confounding",
        "mediating",
        "moderating",
    ]
    unit: str | None = None
    value_range: str | None = None
    description: str | None = None


class NullAlternativePair(CamelModel):
    null_hypothesis: str
    alternative_hypothesis: str
    variables: list[str] = Field(default_factory=list)
    experimental_scope: str


class HypothesisScoreBreakdown(CamelModel):
    """Deterministic prioritization score breakdown (not a truth probability)."""

    evidence_support: float = Field(ge=0.0, le=100.0)
    scientific_plausibility: float = Field(ge=0.0, le=100.0)
    novelty_estimate: float = Field(ge=0.0, le=100.0)
    specificity_score: float = Field(ge=0.0, le=100.0)
    testability_score: float = Field(ge=0.0, le=100.0)
    falsifiability_score: float = Field(ge=0.0, le=100.0)
    gap_relevance_score: float = Field(ge=0.0, le=100.0)
    feasibility_estimate: float = Field(ge=0.0, le=100.0)
    contradiction_risk: float = Field(ge=0.0, le=100.0)
    overall_prioritization_score: float = Field(ge=0.0, le=100.0)
    formula_explanation: str


class HypothesisVersionEntry(CamelModel):
    version: int = Field(ge=1)
    statement: str
    rationale: str
    changed_fields: list[str] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_by: str = "system"


class HypothesisRecord(CamelModel):
    """Complete structured, falsifiable hypothesis schema compatible with Modules 08 & 09."""

    hypothesis_id: str
    research_id: str | None = None
    title: str
    statement: str
    category: HypothesisCategory
    domain: str
    version: int = 1

    # Research context
    research_question: str
    source_gap_ids: list[str] = Field(default_factory=list)
    problem_description: str
    scientific_concepts: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)

    # Scientific formulation
    proposed_relationship: str
    proposed_mechanism: str | None = None
    mechanism_is_speculative: bool = True
    variables: list[HypothesisVariable] = Field(default_factory=list)
    system_scope: str
    boundary_conditions: list[str] = Field(default_factory=list)
    null_alternative: NullAlternativePair | None = None

    # Predictions & falsification
    expected_observations: list[str] = Field(default_factory=list)
    expected_direction: str | None = None
    applicable_conditions: list[str] = Field(default_factory=list)
    falsification_criteria: list[str] = Field(default_factory=list)

    # Justification & provenance
    supporting_evidence: list[HypothesisEvidenceItem] = Field(default_factory=list)
    contradictory_evidence: list[HypothesisEvidenceItem] = Field(default_factory=list)
    mechanistic_rationale: str
    assumptions: list[str] = Field(default_factory=list)
    alternative_explanations: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)

    # Evaluation
    score_breakdown: HypothesisScoreBreakdown
    overall_score: float = Field(ge=0.0, le=100.0)
    evaluation_explanation: str
    quality_passed: bool = True
    quality_issues: list[str] = Field(default_factory=list)

    # Governance
    review_status: HypothesisReviewStatus = HypothesisReviewStatus.GENERATED
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_notes: str | None = None
    version_history: list[HypothesisVersionEntry] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class HypothesisContext(BaseModel):
    """Internal scientific context assembled from Modules 03-06."""

    research_id: str | None = None
    research_question: str
    domain: str
    constraints: str | None = None
    gaps: list[dict] = Field(default_factory=list)
    entities: list[dict] = Field(default_factory=list)
    assertions: list[dict] = Field(default_factory=list)
    contradictions: list[dict] = Field(default_factory=list)
    papers: list[dict] = Field(default_factory=list)
    extractions: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
