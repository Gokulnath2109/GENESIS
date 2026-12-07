from app.core.exceptions import GenesisError


class ScientificCriticismError(GenesisError):
    def __init__(
        self,
        detail: str = "Scientific criticism error.",
        status_code: int = 422,
        code: str = "SCIENTIFIC_CRITICISM_ERROR",
    ) -> None:
        super().__init__(status_code, code, detail)


class InvalidReviewRequestError(ScientificCriticismError):
    def __init__(self, detail: str = "Invalid scientific review request.") -> None:
        super().__init__(detail, 422, "INVALID_REVIEW_REQUEST")


class ReviewNotFoundError(ScientificCriticismError):
    def __init__(self, detail: str = "Scientific review was not found.") -> None:
        super().__init__(detail, 404, "REVIEW_NOT_FOUND")


class ReviewTargetNotFoundError(ScientificCriticismError):
    def __init__(self, detail: str = "Review target record was not found.") -> None:
        super().__init__(detail, 404, "REVIEW_TARGET_NOT_FOUND")


class CriticismNotFoundError(ScientificCriticismError):
    def __init__(self, detail: str = "Criticism record was not found.") -> None:
        super().__init__(detail, 404, "CRITICISM_NOT_FOUND")


class InvalidRebuttalError(ScientificCriticismError):
    def __init__(self, detail: str = "Invalid or non-responsive rebuttal.") -> None:
        super().__init__(detail, 422, "INVALID_REBUTTAL")


class DebateRoundLimitExceededError(ScientificCriticismError):
    def __init__(self, detail: str = "Debate round limit exceeded.") -> None:
        super().__init__(detail, 422, "DEBATE_ROUND_LIMIT_EXCEEDED")


class InvalidHumanReviewTransitionError(ScientificCriticismError):
    def __init__(self, detail: str = "Invalid human review state transition.") -> None:
        super().__init__(detail, 422, "INVALID_HUMAN_REVIEW_TRANSITION")


class UnauthorizedHumanReviewError(ScientificCriticismError):
    def __init__(self, detail: str = "Authorized human reviewer identity is required.") -> None:
        super().__init__(detail, 403, "UNAUTHORIZED_HUMAN_REVIEW")
