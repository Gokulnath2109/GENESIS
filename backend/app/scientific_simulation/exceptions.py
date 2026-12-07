from app.core.exceptions import GenesisError


class ScientificSimulationError(GenesisError):
    def __init__(
        self,
        detail: str = "Scientific simulation error.",
        status_code: int = 422,
        code: str = "SIMULATION_ERROR",
    ) -> None:
        super().__init__(status_code, code, detail)


class InvalidSimulationRequestError(ScientificSimulationError):
    def __init__(self, detail: str = "Invalid simulation request.") -> None:
        super().__init__(detail, 422, "INVALID_SIMULATION_REQUEST")


class SimulationModelNotFoundError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulation model was not found.") -> None:
        super().__init__(detail, 404, "SIMULATION_MODEL_NOT_FOUND")


class SimulationNotFoundError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulation job was not found.") -> None:
        super().__init__(detail, 404, "SIMULATION_NOT_FOUND")


class UnsupportedModelCategoryError(ScientificSimulationError):
    def __init__(self, detail: str = "Unsupported simulation model category.") -> None:
        super().__init__(detail, 422, "UNSUPPORTED_MODEL_CATEGORY")


class InvalidSimulationEquationError(ScientificSimulationError):
    def __init__(self, detail: str = "Invalid or unsafe simulation equation.") -> None:
        super().__init__(detail, 422, "INVALID_SIMULATION_EQUATION")


class MissingSimulationParametersError(ScientificSimulationError):
    def __init__(self, detail: str = "Required simulation parameter value is missing.") -> None:
        super().__init__(detail, 422, "MISSING_SIMULATION_PARAMETERS")


class InvalidSimulationUnitError(ScientificSimulationError):
    def __init__(self, detail: str = "Unknown or invalid physical unit in simulation.") -> None:
        super().__init__(detail, 422, "INVALID_SIMULATION_UNIT")


class SimulationDimensionalMismatchError(ScientificSimulationError):
    def __init__(self, detail: str = "Dimensional inconsistency in simulation model.") -> None:
        super().__init__(detail, 422, "SIMULATION_DIMENSIONAL_MISMATCH")


class MissingInitialConditionsError(ScientificSimulationError):
    def __init__(self, detail: str = "Required initial conditions are missing.") -> None:
        super().__init__(detail, 422, "MISSING_INITIAL_CONDITIONS")


class InvalidBoundaryConditionsError(ScientificSimulationError):
    def __init__(self, detail: str = "Invalid or unsupported boundary conditions.") -> None:
        super().__init__(detail, 422, "INVALID_BOUNDARY_CONDITIONS")


class UnsupportedSolverError(ScientificSimulationError):
    def __init__(self, detail: str = "Unsupported numerical solver.") -> None:
        super().__init__(detail, 422, "UNSUPPORTED_SOLVER")


class NumericalInstabilityError(ScientificSimulationError):
    def __init__(self, detail: str = "Numerical instability or overflow detected during simulation.") -> None:
        super().__init__(detail, 422, "NUMERICAL_INSTABILITY")


class SimulationNonConvergenceError(ScientificSimulationError):
    def __init__(self, detail: str = "Numerical solver failed to converge within tolerance/step limits.") -> None:
        super().__init__(detail, 422, "SIMULATION_NON_CONVERGENCE")


class InvalidSimulationDomainError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulation encountered a mathematical domain error.") -> None:
        super().__init__(detail, 422, "INVALID_SIMULATION_DOMAIN")


class ResourceLimitExceededError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulation resource limit exceeded.") -> None:
        super().__init__(detail, 422, "RESOURCE_LIMIT_EXCEEDED")


class SimulationTimeoutError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulation execution timed out.") -> None:
        super().__init__(detail, 408, "SIMULATION_TIMEOUT")


class SimulationCancelledError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulation execution was cancelled.") -> None:
        super().__init__(detail, 409, "SIMULATION_CANCELLED")


class IncompatibleSimulationComparisonError(ScientificSimulationError):
    def __init__(self, detail: str = "Simulations are not scientifically comparable.") -> None:
        super().__init__(detail, 422, "INCOMPATIBLE_SIMULATION_COMPARISON")
