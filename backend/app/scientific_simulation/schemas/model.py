from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field

from app.schemas.api import CamelModel


class ModelCategory(StrEnum):
    ALGEBRAIC_MODEL = "ALGEBRAIC_MODEL"
    ORDINARY_DIFFERENTIAL_EQUATION = "ORDINARY_DIFFERENTIAL_EQUATION"
    DISCRETE_TIME_MODEL = "DISCRETE_TIME_MODEL"
    STOCHASTIC_MODEL = "STOCHASTIC_MODEL"
    PARAMETERIZED_MODEL = "PARAMETERIZED_MODEL"
    PARTIAL_DIFFERENTIAL_EQUATION = "PARTIAL_DIFFERENTIAL_EQUATION"  # explicitly unsupported


class ModelProvenance(StrEnum):
    USER_SUPPLIED = "USER_SUPPLIED"
    LITERATURE_SOURCED = "LITERATURE_SOURCED"
    HYPOTHESIS_DERIVED = "HYPOTHESIS_DERIVED"
    MATHEMATICALLY_DERIVED = "MATHEMATICALLY_DERIVED"
    EXPERIMENTALLY_FITTED = "EXPERIMENTALLY_FITTED"
    MODEL_ASSUMPTION = "MODEL_ASSUMPTION"


class SimulationParameter(CamelModel):
    parameter_id: str | None = None
    symbol: str = Field(min_length=1, max_length=32)
    name: str
    value: float | None = None
    unit: str | None = None
    allowed_range: tuple[float, float] | None = None
    uncertainty: float | None = Field(default=None, ge=0.0)
    source: str = "user_supplied"
    value_origin: Literal["measured", "estimated", "assumed", "user_supplied", "unknown"] = "user_supplied"


class InitialCondition(CamelModel):
    state_variable: str = Field(min_length=1, max_length=32)
    initial_value: float
    unit: str | None = None
    initial_time: float = 0.0
    source: str = "user_supplied"
    status: Literal["measured", "estimated", "assumed", "user_supplied"] = "user_supplied"


class BoundaryCondition(CamelModel):
    variable: str
    condition_type: Literal["domain_bound", "clamp", "periodic", "dirichlet_unsupported", "neumann_unsupported"] = "domain_bound"
    min_value: float | None = None
    max_value: float | None = None
    description: str | None = None


class SolverConfig(CamelModel):
    method: Literal[
        "direct_algebraic",
        "euler",
        "rk4",
        "discrete_step",
        "monte_carlo",
    ] = "rk4"
    t_start: float = 0.0
    t_end: float = 10.0
    dt: float = Field(default=0.1, gt=0.0)
    num_steps: int | None = Field(default=None, ge=1)
    tolerance: float = Field(default=1e-6, gt=0.0)
    max_iterations: int = Field(default=10000, ge=1)
    random_seed: int | None = None
    monte_carlo_samples: int = Field(default=100, ge=1)
    sample_stride: int = Field(default=1, ge=1)


class ModelEquationSpec(CamelModel):
    target: str = Field(min_length=1, max_length=32)
    expression: str = Field(min_length=1, max_length=500)
    unit: str | None = None
    description: str | None = None


class SimulationModelSpec(CamelModel):
    model_id: str | None = None
    name: str
    description: str | None = None
    domain: str = "general_science"
    category: ModelCategory
    equations: list[ModelEquationSpec] = Field(min_length=1)
    state_variables: list[str] = Field(default_factory=list)
    independent_variable: str = "t"
    parameters: list[SimulationParameter] = Field(default_factory=list)
    initial_conditions: list[InitialCondition] = Field(default_factory=list)
    boundary_conditions: list[BoundaryCondition] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    validity_range: dict[str, Any] = Field(default_factory=dict)
    version: int = 1
    provenance: ModelProvenance = ModelProvenance.USER_SUPPLIED
    source_analysis_id: str | None = None
    hypothesis_id: str | None = None
    experiment_design_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
