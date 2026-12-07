from datetime import UTC, datetime
from typing import Literal

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_criticism.schemas.enums import (
    ArgumentPosition,
    CriticismCategory,
    CriticismSeverity,
    EvidenceSupportType,
    ResolutionStatus,
    ReviewerRole,
    ReviewTargetType,
)


class EvidenceReference(CamelModel):
    source_type: str  # paper | document | kg_node | hypothesis | math_analysis | experiment | simulation | missing
    source_id: str
    support_type: EvidenceSupportType
    excerpt: str | None = None
    relationship_note: str


class CriticismRecord(CamelModel):
    criticism_id: str
    target_type: ReviewTargetType
    target_id: str
    reviewer_role: ReviewerRole
    category: CriticismCategory
    severity: CriticismSeverity
    description: str
    challenged_claim: str
    reason: str
    evidence_refs: list[EvidenceReference] = Field(default_factory=list)
    scientific_impact: str
    recommended_action: str
    resolution_status: ResolutionStatus = ResolutionStatus.OPEN
    resolution_notes: str | None = None
    confidence_rationale: str


class ArgumentRecord(CamelModel):
    argument_id: str
    round_number: int = 1
    position: ArgumentPosition
    claim: str
    reasoning_summary: str
    evidence_refs: list[EvidenceReference] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    reviewer_role: ReviewerRole
    target_id: str
    confidence_rationale: str


class RebuttalRecord(CamelModel):
    rebuttal_id: str
    criticism_id: str
    responder: str
    response_summary: str
    addressed_points: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceReference] = Field(default_factory=list)
    unresolved_issues: list[str] = Field(default_factory=list)
    outcome: Literal[
        "FULLY_RESOLVE",
        "PARTIALLY_RESOLVE",
        "NOT_RESOLVE",
        "INTRODUCE_NEW_CONCERN",
        "NEEDS_MORE_EVIDENCE",
    ]
    assessment_rationale: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DebateRoundRecord(CamelModel):
    round_number: int = Field(ge=1)
    objective: str
    participants: list[ReviewerRole] = Field(default_factory=list)
    arguments: list[ArgumentRecord] = Field(default_factory=list)
    rebuttals: list[RebuttalRecord] = Field(default_factory=list)
    unresolved_disagreements: list[str] = Field(default_factory=list)
    status: Literal["COMPLETED", "PARTIAL", "BOUNDED_STOP"] = "COMPLETED"


class AlternativeExplanationRecord(CamelModel):
    explanation_id: str
    title: str
    description: str
    scientific_rationale: str
    relevant_variables: list[str] = Field(default_factory=list)
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    investigation_plan: str
    is_speculative_proposal: bool = True
    confidence_rationale: str
