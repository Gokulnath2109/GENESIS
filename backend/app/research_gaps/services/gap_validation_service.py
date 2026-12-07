from app.research_gaps.exceptions import InvalidValidationTransitionError
from app.research_gaps.schemas.gap import GapValidationStatus, ResearchGapCandidate
from app.research_gaps.services.evidence_analysis_service import EvidenceAnalysisService

_ALLOWED_TRANSITIONS: dict[GapValidationStatus, set[GapValidationStatus]] = {
    GapValidationStatus.PROPOSED: {
        GapValidationStatus.NEEDS_MORE_EVIDENCE,
        GapValidationStatus.UNDER_REVIEW,
        GapValidationStatus.SUPPORTED,
        GapValidationStatus.REJECTED,
    },
    GapValidationStatus.NEEDS_MORE_EVIDENCE: {
        GapValidationStatus.UNDER_REVIEW,
        GapValidationStatus.SUPPORTED,
        GapValidationStatus.REJECTED,
    },
    GapValidationStatus.UNDER_REVIEW: {
        GapValidationStatus.NEEDS_MORE_EVIDENCE,
        GapValidationStatus.SUPPORTED,
        GapValidationStatus.REJECTED,
    },
    GapValidationStatus.SUPPORTED: {
        GapValidationStatus.UNDER_REVIEW,
        GapValidationStatus.REJECTED,
    },
    GapValidationStatus.REJECTED: {
        GapValidationStatus.UNDER_REVIEW,
    },
}


class GapValidationService:
    """Evaluates candidate gap quality and enforces controlled validation state transitions."""

    def __init__(self, evidence_service: EvidenceAnalysisService | None = None) -> None:
        self.evidence_service = evidence_service or EvidenceAnalysisService()

    def initial_validate(self, candidate: ResearchGapCandidate) -> ResearchGapCandidate:
        has_prov = self.evidence_service.has_traceable_provenance(candidate.supporting_evidence)
        if not has_prov or len(candidate.title.strip()) < 8:
            return candidate.model_copy(
                update={
                    "validation_status": GapValidationStatus.NEEDS_MORE_EVIDENCE,
                    "validation_explanation": (
                        "Candidate lacks sufficient traceable source provenance or specificity."
                    ),
                }
            )
        if candidate.contradictory_evidence:
            return candidate.model_copy(
                update={
                    "validation_status": GapValidationStatus.UNDER_REVIEW,
                    "validation_explanation": (
                        "Competing or contradictory evidence detected; human review recommended."
                    ),
                }
            )
        return candidate.model_copy(
            update={
                "validation_status": GapValidationStatus.PROPOSED,
                "validation_explanation": (
                    "Machine-detected candidate backed by traceable corpus evidence; awaiting review."
                ),
            }
        )

    def assert_valid_transition(
        self, current: GapValidationStatus, target: GapValidationStatus
    ) -> None:
        if current == target:
            return
        allowed = _ALLOWED_TRANSITIONS.get(current, set())
        if target not in allowed:
            raise InvalidValidationTransitionError(
                f"Transition from '{current.value}' to '{target.value}' is not permitted."
            )
