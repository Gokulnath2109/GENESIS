from app.core.exceptions import GenesisError


class InvalidResearchScopeError(GenesisError):
    def __init__(self, detail: str = "Invalid research gap discovery scope.") -> None:
        super().__init__(422, "INVALID_RESEARCH_SCOPE", detail)


class MissingGapEvidenceError(GenesisError):
    def __init__(self, detail: str = "Insufficient scientific evidence to evaluate gap.") -> None:
        super().__init__(422, "MISSING_GAP_EVIDENCE", detail)


class GapDiscoveryError(GenesisError):
    def __init__(self, detail: str = "Research gap discovery failed.") -> None:
        super().__init__(500, "GAP_DISCOVERY_ERROR", detail)


class GapValidationError(GenesisError):
    def __init__(self, detail: str = "Research gap validation failed.") -> None:
        super().__init__(422, "GAP_VALIDATION_ERROR", detail)


class InvalidValidationTransitionError(GenesisError):
    def __init__(self, detail: str = "Invalid gap validation status transition.") -> None:
        super().__init__(409, "INVALID_VALIDATION_TRANSITION", detail)


class GapNotFoundError(GenesisError):
    def __init__(self, detail: str = "Research gap not found.") -> None:
        super().__init__(404, "GAP_NOT_FOUND", detail)


class DuplicateGapError(GenesisError):
    def __init__(self, detail: str = "Duplicate research gap identifier.") -> None:
        super().__init__(409, "DUPLICATE_GAP", detail)
