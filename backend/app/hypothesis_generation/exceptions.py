from app.core.exceptions import GenesisError


class InvalidHypothesisRequestError(GenesisError):
    def __init__(self, detail: str = "Invalid hypothesis generation request.") -> None:
        super().__init__(422, "INVALID_HYPOTHESIS_REQUEST", detail)


class InsufficientScientificContextError(GenesisError):
    def __init__(self, detail: str = "Insufficient scientific context for hypothesis generation.") -> None:
        super().__init__(422, "INSUFFICIENT_SCIENTIFIC_CONTEXT", detail)


class HypothesisGenerationError(GenesisError):
    def __init__(self, detail: str = "Hypothesis generation failed.") -> None:
        super().__init__(500, "HYPOTHESIS_GENERATION_ERROR", detail)


class InvalidHypothesisStructureError(GenesisError):
    def __init__(self, detail: str = "Generated hypothesis failed structural quality validation.") -> None:
        super().__init__(422, "INVALID_HYPOTHESIS_STRUCTURE", detail)


class HypothesisNotFoundError(GenesisError):
    def __init__(self, detail: str = "Hypothesis not found.") -> None:
        super().__init__(404, "HYPOTHESIS_NOT_FOUND", detail)


class InvalidReviewTransitionError(GenesisError):
    def __init__(self, detail: str = "Invalid hypothesis review status transition.") -> None:
        super().__init__(409, "INVALID_REVIEW_TRANSITION", detail)


class DuplicateHypothesisError(GenesisError):
    def __init__(self, detail: str = "Duplicate hypothesis detected.") -> None:
        super().__init__(409, "DUPLICATE_HYPOTHESIS", detail)
