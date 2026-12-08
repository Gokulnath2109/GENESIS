from app.core.exceptions import GenesisError


class ScientificValidationError(GenesisError):
    def __init__(
        self,
        detail: str = "Scientific validation error.",
        status_code: int = 422,
        code: str = "SCIENTIFIC_VALIDATION_ERROR",
    ) -> None:
        super().__init__(status_code, code, detail)


class InvalidValidationRequestError(ScientificValidationError):
    def __init__(self, detail: str = "Invalid scientific validation request.") -> None:
        super().__init__(detail, 422, "INVALID_VALIDATION_REQUEST")


class ValidationNotFoundError(ScientificValidationError):
    def __init__(self, detail: str = "Validation run was not found.") -> None:
        super().__init__(detail, 404, "VALIDATION_NOT_FOUND")


class ValidationTargetNotFoundError(ScientificValidationError):
    def __init__(self, detail: str = "Validation target record was not found.") -> None:
        super().__init__(detail, 404, "VALIDATION_TARGET_NOT_FOUND")


class InvalidHumanValidationTransitionError(ScientificValidationError):
    def __init__(self, detail: str = "Invalid human validation review transition.") -> None:
        super().__init__(detail, 422, "INVALID_HUMAN_VALIDATION_TRANSITION")


class UnauthorizedValidationReviewError(ScientificValidationError):
    def __init__(self, detail: str = "Authenticated reviewer identity is required.") -> None:
        super().__init__(detail, 403, "UNAUTHORIZED_VALIDATION_REVIEW")


class RevalidationConflictError(ScientificValidationError):
    def __init__(self, detail: str = "Cannot revalidate an unfinalized validation run.") -> None:
        super().__init__(detail, 409, "REVALIDATION_CONFLICT")
