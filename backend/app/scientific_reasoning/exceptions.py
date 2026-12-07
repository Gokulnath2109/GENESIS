from app.core.exceptions import GenesisError


class InvalidMathExpressionError(GenesisError):
    def __init__(self, detail: str = "Invalid or unsafe mathematical expression.") -> None:
        super().__init__(422, "INVALID_MATH_EXPRESSION", detail)


class UnsupportedMathOperationError(GenesisError):
    def __init__(self, detail: str = "Unsupported mathematical operation.") -> None:
        super().__init__(422, "UNSUPPORTED_MATH_OPERATION", detail)


class UndefinedVariableError(GenesisError):
    def __init__(self, detail: str = "Expression references an undefined variable.") -> None:
        super().__init__(422, "UNDEFINED_VARIABLE", detail)


class MissingParameterError(GenesisError):
    def __init__(self, detail: str = "Required numerical parameter value is missing.") -> None:
        super().__init__(422, "MISSING_PARAMETER", detail)


class InvalidUnitError(GenesisError):
    def __init__(self, detail: str = "Unknown or invalid physical unit.") -> None:
        super().__init__(422, "INVALID_UNIT", detail)


class DimensionalMismatchError(GenesisError):
    def __init__(self, detail: str = "Dimensional inconsistency detected.") -> None:
        super().__init__(422, "DIMENSIONAL_MISMATCH", detail)


class InvalidMathDomainError(GenesisError):
    def __init__(self, detail: str = "Input lies outside the valid mathematical domain.") -> None:
        super().__init__(422, "INVALID_MATH_DOMAIN", detail)


class DivisionByZeroDomainError(GenesisError):
    def __init__(self, detail: str = "Division by zero encountered in mathematical evaluation.") -> None:
        super().__init__(422, "DIVISION_BY_ZERO", detail)


class SolverNonConvergenceError(GenesisError):
    def __init__(self, detail: str = "Numerical solver failed to converge within iteration limit.") -> None:
        super().__init__(422, "SOLVER_NON_CONVERGENCE", detail)


class StatisticalAssumptionError(GenesisError):
    def __init__(self, detail: str = "Statistical test assumptions are violated or dataset is invalid.") -> None:
        super().__init__(422, "STATISTICAL_ASSUMPTION_VIOLATION", detail)


class InsufficientDatasetError(GenesisError):
    def __init__(self, detail: str = "Insufficient dataset observations for requested analysis.") -> None:
        super().__init__(422, "INSUFFICIENT_DATASET", detail)


class AnalysisNotFoundError(GenesisError):
    def __init__(self, detail: str = "Scientific analysis record not found.") -> None:
        super().__init__(404, "ANALYSIS_NOT_FOUND", detail)
