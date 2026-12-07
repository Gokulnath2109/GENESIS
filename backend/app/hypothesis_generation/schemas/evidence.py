from enum import StrEnum

from app.schemas.api import CamelModel


class HypothesisEvidenceRole(StrEnum):
    SUPPORTING = "SUPPORTING"
    CONTRADICTING = "CONTRADICTING"
    CONTEXTUAL = "CONTEXTUAL"


class HypothesisEvidenceItem(CamelModel):
    """Traceable scientific evidence item linked to Modules 03-06."""

    source_type: str
    paper_id: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    document_id: str | None = None
    claim_id: str | None = None
    evidence_id: str | None = None
    kg_node_id: str | None = None
    kg_relationship_id: str | None = None
    gap_id: str | None = None
    page_number: int | None = None
    section_name: str | None = None
    text_excerpt: str | None = None
    publication_year: int | None = None
    role: HypothesisEvidenceRole = HypothesisEvidenceRole.SUPPORTING
    rationale: str
