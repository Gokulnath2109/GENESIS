from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.knowledge_graph.ontology import (
    EntityCategory,
    ScientificPredicate,
    VerificationStatus,
)
from app.schemas.api import CamelModel


class GraphEntityNode(BaseModel):
    entity_id: str
    original_name: str
    canonical_name: str
    normalized_search_name: str
    entity_type: EntityCategory
    aliases: list[str] = Field(default_factory=list)
    external_ids: dict[str, str] = Field(default_factory=dict)
    source_document_ids: list[str] = Field(default_factory=list)
    source_paper_ids: list[str] = Field(default_factory=list)
    research_ids: list[str] = Field(default_factory=list)
    extraction_method: str = "rule_based"
    extraction_version: str = "0.5.0"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class GraphPaperNode(BaseModel):
    paper_id: str
    title: str
    doi: str | None = None
    arxiv_id: str | None = None
    publication_year: int | None = None
    venue: str | None = None
    authors: list[str] = Field(default_factory=list)


class GraphDocumentNode(BaseModel):
    document_id: str
    research_id: str | None = None
    source_paper_id: str | None = None
    filename: str
    page_count: int = 0
    extraction_status: str = "completed"


class GraphClaimNode(BaseModel):
    claim_id: str
    claim_text: str
    claim_type: str
    document_id: str
    research_id: str | None = None
    page_number: int
    section_name: str | None = None
    validation_status: str = "verified_quote"


class EvidencePassageNode(BaseModel):
    evidence_id: str
    document_id: str
    research_id: str | None = None
    page_number: int
    section_name: str | None = None
    passage_text: str
    character_start: int | None = None
    character_end: int | None = None


class RelationshipAssertion(BaseModel):
    assertion_id: str
    subject_entity_id: str
    predicate: ScientificPredicate
    object_entity_id: str
    research_id: str | None = None
    source_document_id: str
    source_claim_id: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    source_page_numbers: list[int] = Field(default_factory=list)
    supporting_passages: list[str] = Field(default_factory=list)
    extraction_method: str = "rule_based"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    verification_status: VerificationStatus = VerificationStatus.CANDIDATE
    reviewer_notes: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class KnowledgeIngestionBundle(BaseModel):
    """Canonical bundle mapping Module 03 + Module 04 records into Module 05."""

    research_id: str | None = None
    paper: GraphPaperNode | None = None
    document: GraphDocumentNode
    sections: list[dict[str, Any]] = Field(default_factory=list)
    entities: list[dict[str, Any]] = Field(default_factory=list)
    claims: list[dict[str, Any]] = Field(default_factory=list)
    evidence_passages: list[EvidencePassageNode] = Field(default_factory=list)
    tables: list[dict[str, Any]] = Field(default_factory=list)
    figures: list[dict[str, Any]] = Field(default_factory=list)
    equations: list[dict[str, Any]] = Field(default_factory=list)
    references: list[dict[str, Any]] = Field(default_factory=list)
    extraction_metadata: dict[str, Any] = Field(default_factory=dict)


class GraphIngestionResult(CamelModel):
    ingestion_id: str
    document_id: str
    research_id: str | None = None
    status: str = "completed"
    entities_upserted: int = 0
    claims_upserted: int = 0
    evidence_upserted: int = 0
    assertions_upserted: int = 0
    warnings: list[str] = Field(default_factory=list)


class EntityMergeRequest(CamelModel):
    source_entity_id: str
    target_entity_id: str
    reason: str = "Manual entity resolution"


class EntityMergeRecord(CamelModel):
    merge_id: str
    source_entity_id: str
    target_entity_id: str
    reason: str
    merged_by: str
    merged_at: datetime


class ContradictionCandidate(CamelModel):
    candidate_id: str
    entity_pair: tuple[str, str]
    claim_a: GraphClaimNode
    claim_b: GraphClaimNode
    explanation: str
    requires_human_review: bool = True


class GraphStatistics(CamelModel):
    backend: str
    persistent: bool
    node_count: int = 0
    relationship_assertion_count: int = 0
    entity_count: int = 0
    research_paper_count: int = 0
    document_count: int = 0
    claim_count: int = 0
    evidence_count: int = 0
    candidate_relationship_count: int = 0
    human_verified_relationship_count: int = 0


class ReactFlowKnowledgeNode(CamelModel):
    id: str
    label: str
    entity_type: str
    summary: str
    paper_references: list[str] = Field(default_factory=list)
    source_documents: list[str] = Field(default_factory=list)
    position: dict[str, int]


class ReactFlowKnowledgeEdge(CamelModel):
    id: str
    source: str
    target: str
    relationship: str
    confidence: float | None = None
    verification_status: str = "candidate"
    evidence_references: list[str] = Field(default_factory=list)


class ReactFlowKnowledgeGraphResponse(CamelModel):
    project_id: str | None = None
    module_available: bool = True
    backend: str = "memory"
    persistent: bool = False
    nodes: list[ReactFlowKnowledgeNode] = Field(default_factory=list)
    edges: list[ReactFlowKnowledgeEdge] = Field(default_factory=list)


class KnowledgeSearchRequest(CamelModel):
    query: str = Field(min_length=1, max_length=300)
    entity_type: str | None = None
    research_id: str | None = None
    limit: int = Field(default=50, ge=1, le=200)
