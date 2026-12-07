from app.core.exceptions import GenesisError


class ExperimentDesignError(GenesisError):
    def __init__(
        self,
        detail: str = "Experiment design error.",
        status_code: int = 422,
        code: str = "EXPERIMENT_DESIGN_ERROR",
    ) -> None:
        super().__init__(status_code, code, detail)


class InvalidExperimentRequestError(ExperimentDesignError):
    def __init__(self, detail: str = "Invalid experiment design request.") -> None:
        super().__init__(detail, 422, "INVALID_EXPERIMENT_REQUEST")


class InsufficientHypothesisError(ExperimentDesignError):
    def __init__(self, detail: str = "Hypothesis lacks sufficient specification for experiment design.") -> None:
        super().__init__(detail, 422, "INSUFFICIENT_HYPOTHESIS")


class MissingExperimentalVariablesError(ExperimentDesignError):
    def __init__(self, detail: str = "Required experimental variables are missing.") -> None:
        super().__init__(detail, 422, "MISSING_EXPERIMENTAL_VARIABLES")


class UnsupportedStudyCategoryError(ExperimentDesignError):
    def __init__(self, detail: str = "Unsupported experimental study category.") -> None:
        super().__init__(detail, 422, "UNSUPPORTED_STUDY_CATEGORY")


class InvalidFactorLevelsError(ExperimentDesignError):
    def __init__(self, detail: str = "Invalid experimental factor levels.") -> None:
        super().__init__(detail, 422, "INVALID_FACTOR_LEVELS")


class FactorialDesignTooLargeError(ExperimentDesignError):
    def __init__(self, detail: str = "Factorial design exceeds maximum allowed combinations.") -> None:
        super().__init__(detail, 422, "FACTORIAL_DESIGN_TOO_LARGE")


class InsufficientSampleSizeInputsError(ExperimentDesignError):
    def __init__(self, detail: str = "Insufficient inputs for sample size estimation.") -> None:
        super().__init__(detail, 422, "INSUFFICIENT_SAMPLE_SIZE_INPUTS")


class InvalidStatisticalAssumptionError(ExperimentDesignError):
    def __init__(self, detail: str = "Invalid statistical planning assumption.") -> None:
        super().__init__(detail, 422, "INVALID_STATISTICAL_ASSUMPTION")


class SafetyReviewRequiredError(ExperimentDesignError):
    def __init__(self, detail: str = "Human safety or ethics review is required before approval.") -> None:
        super().__init__(detail, 403, "SAFETY_REVIEW_REQUIRED")


class InvalidReviewTransitionError(ExperimentDesignError):
    def __init__(self, detail: str = "Invalid experiment design review state transition.") -> None:
        super().__init__(detail, 422, "INVALID_REVIEW_TRANSITION")


class ExperimentDesignNotFoundError(ExperimentDesignError):
    def __init__(self, detail: str = "Experiment design was not found.") -> None:
        super().__init__(detail, 404, "EXPERIMENT_DESIGN_NOT_FOUND")
