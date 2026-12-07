from app.hypothesis_generation.exceptions import InvalidReviewTransitionError
from app.hypothesis_generation.schemas.hypothesis import HypothesisReviewStatus

_ALLOWED_REVIEW_TRANSITIONS: dict[HypothesisReviewStatus, set[HypothesisReviewStatus]] = {
    HypothesisReviewStatus.GENERATED: {
        HypothesisReviewStatus.NEEDS_MORE_EVIDENCE,
        HypothesisReviewStatus.UNDER_REVIEW,
        HypothesisReviewStatus.APPROVED,
        HypothesisReviewStatus.REJECTED,
        HypothesisReviewStatus.NEEDS_REVISION,
    },
    HypothesisReviewStatus.NEEDS_MORE_EVIDENCE: {
        HypothesisReviewStatus.UNDER_REVIEW,
        HypothesisReviewStatus.APPROVED,
        HypothesisReviewStatus.REJECTED,
        HypothesisReviewStatus.NEEDS_REVISION,
    },
    HypothesisReviewStatus.UNDER_REVIEW: {
        HypothesisReviewStatus.NEEDS_MORE_EVIDENCE,
        HypothesisReviewStatus.APPROVED,
        HypothesisReviewStatus.REJECTED,
        HypothesisReviewStatus.NEEDS_REVISION,
    },
    HypothesisReviewStatus.NEEDS_REVISION: {
        HypothesisReviewStatus.UNDER_REVIEW,
        HypothesisReviewStatus.APPROVED,
        HypothesisReviewStatus.REJECTED,
        HypothesisReviewStatus.SUPERSEDED,
    },
    HypothesisReviewStatus.APPROVED: {
        HypothesisReviewStatus.UNDER_REVIEW,
        HypothesisReviewStatus.NEEDS_REVISION,
        HypothesisReviewStatus.SUPERSEDED,
    },
    HypothesisReviewStatus.REJECTED: {
        HypothesisReviewStatus.UNDER_REVIEW,
    },
    HypothesisReviewStatus.SUPERSEDED: set(),
}


class HypothesisValidationService:
    """Enforces controlled human-review state transitions."""

    def assert_valid_transition(
        self, current: HypothesisReviewStatus, target: HypothesisReviewStatus
    ) -> None:
        if current == target:
            return
        allowed = _ALLOWED_REVIEW_TRANSITIONS.get(current, set())
        if target not in allowed:
            raise InvalidReviewTransitionError(
                f"Review transition from '{current.value}' to '{target.value}' is not permitted."
            )
