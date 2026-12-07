from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from app.hypothesis_generation.schemas.evidence import (
    HypothesisEvidenceItem,
    HypothesisEvidenceRole,
)
from app.hypothesis_generation.schemas.hypothesis import (
    GapSuitabilityStatus,
    HypothesisCategory,
    HypothesisContext,
    HypothesisVariable,
    NullAlternativePair,
)


def evaluate_gap_suitability(gap: dict) -> tuple[GapSuitabilityStatus, str]:
    """Determines whether a Module 06 research gap can responsibly support a hypothesis."""
    if gap.get("validation_status") == "REJECTED":
        return (
            GapSuitabilityStatus.NOT_HYPOTHESIS_SUITABLE,
            "Rejected research gap cannot motivate a valid scientific hypothesis.",
        )
    sup = gap.get("supporting_evidence") or []
    if not sup:
        return (
            GapSuitabilityStatus.NEEDS_MORE_EVIDENCE,
            "Gap lacks traceable supporting evidence; retrieve additional sources first.",
        )
    concepts = gap.get("scientific_concepts") or []
    if not concepts and len(str(gap.get("description") or "")) < 20:
        return (
            GapSuitabilityStatus.INSUFFICIENT_CONTEXT,
            "Gap lacks sufficient scientific concepts or problem context.",
        )
    return (
        GapSuitabilityStatus.SUITABLE,
        "Gap has traceable evidence and sufficient scientific concepts.",
    )


def evidence_from_gap(gap: dict) -> tuple[list[HypothesisEvidenceItem], list[HypothesisEvidenceItem]]:
    gap_id = gap.get("gap_id")
    supporting: list[HypothesisEvidenceItem] = []
    contradicting: list[HypothesisEvidenceItem] = []

    for ev in gap.get("supporting_evidence") or []:
        supporting.append(
            HypothesisEvidenceItem(
                source_type=str(ev.get("source_type") or "research_gap"),
                paper_id=ev.get("paper_id"),
                doi=ev.get("doi"),
                arxiv_id=ev.get("arxiv_id"),
                document_id=ev.get("document_id"),
                claim_id=ev.get("claim_id"),
                evidence_id=ev.get("evidence_id"),
                kg_node_id=ev.get("kg_node_id"),
                kg_relationship_id=ev.get("kg_relationship_id"),
                gap_id=gap_id,
                page_number=ev.get("page_number"),
                section_name=ev.get("section_name"),
                text_excerpt=ev.get("text_excerpt"),
                publication_year=ev.get("publication_year"),
                role=HypothesisEvidenceRole.SUPPORTING,
                rationale=str(ev.get("rationale") or "Evidence motivating source research gap."),
            )
        )

    for ev in gap.get("contradictory_evidence") or []:
        contradicting.append(
            HypothesisEvidenceItem(
                source_type=str(ev.get("source_type") or "research_gap"),
                paper_id=ev.get("paper_id"),
                doi=ev.get("doi"),
                arxiv_id=ev.get("arxiv_id"),
                document_id=ev.get("document_id"),
                claim_id=ev.get("claim_id"),
                evidence_id=ev.get("evidence_id"),
                kg_node_id=ev.get("kg_node_id"),
                kg_relationship_id=ev.get("kg_relationship_id"),
                gap_id=gap_id,
                page_number=ev.get("page_number"),
                section_name=ev.get("section_name"),
                text_excerpt=ev.get("text_excerpt"),
                publication_year=ev.get("publication_year"),
                role=HypothesisEvidenceRole.CONTRADICTING,
                rationale=str(ev.get("rationale") or "Contradictory evidence from source gap."),
            )
        )

    return supporting, contradicting


class RawHypothesisCandidate(BaseModel):
    title: str
    statement: str
    category: HypothesisCategory
    source_gap_ids: list[str] = Field(default_factory=list)
    problem_description: str
    scientific_concepts: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    proposed_relationship: str
    proposed_mechanism: str | None = None
    mechanism_is_speculative: bool = True
    variables: list[HypothesisVariable] = Field(default_factory=list)
    system_scope: str
    boundary_conditions: list[str] = Field(default_factory=list)
    null_alternative: NullAlternativePair | None = None
    expected_observations: list[str] = Field(default_factory=list)
    expected_direction: str | None = None
    applicable_conditions: list[str] = Field(default_factory=list)
    falsification_criteria: list[str] = Field(default_factory=list)
    supporting_evidence: list[HypothesisEvidenceItem] = Field(default_factory=list)
    contradictory_evidence: list[HypothesisEvidenceItem] = Field(default_factory=list)
    mechanistic_rationale: str
    assumptions: list[str] = Field(default_factory=list)
    alternative_explanations: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


class BaseHypothesisGenerator(ABC):
    """Abstract generator producing structured, falsifiable hypothesis candidates."""

    generator_name: str
    category: HypothesisCategory

    @abstractmethod
    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        """Generate candidate hypotheses from validated scientific context and suitable gaps."""
