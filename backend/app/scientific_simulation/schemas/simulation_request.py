from typing import Literal

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_simulation.schemas.model import (
    BoundaryCondition,
    InitialCondition,
    SimulationModelSpec,
    SolverConfig,
)


class ParameterSweepAxis(CamelModel):
    symbol: str = Field(min_length=1, max_length=32)
    scale: Literal["linear", "log", "explicit"] = "linear"
    start: float | None = None
    stop: float | None = None
    num_points: int | None = Field(default=None, ge=1)
    values: list[float] | None = None


class DistributionSpec(CamelModel):
    symbol: str = Field(min_length=1, max_length=32)
    distribution: Literal["uniform", "normal", "triangular"]
    params: dict[str, float]
    justification: str = "User-specified uncertainty distribution"


class CreateSimulationRequest(CamelModel):
    model_id: str | None = None
    model_spec: SimulationModelSpec | None = None
    hypothesis_id: str | None = None
    mathematical_analysis_id: str | None = None
    experiment_design_id: str | None = None
    research_id: str | None = None

    parameter_overrides: dict[str, float] = Field(default_factory=dict)
    initial_conditions: list[InitialCondition] = Field(default_factory=list)
    boundary_conditions: list[BoundaryCondition] = Field(default_factory=list)
    solver_config: SolverConfig = Field(default_factory=SolverConfig)
    requested_outputs: list[str] = Field(default_factory=list)
    distributions: list[DistributionSpec] = Field(default_factory=list)
    sweep_axes: list[ParameterSweepAxis] = Field(default_factory=list)
    experimental_observations: dict[str, list[float]] | None = None
    run_convergence_check: bool = False
    run_sensitivity_check: bool = False


class ParameterSweepRequest(CamelModel):
    model_id: str | None = None
    model_spec: SimulationModelSpec | None = None
    parameter_overrides: dict[str, float] = Field(default_factory=dict)
    initial_conditions: list[InitialCondition] = Field(default_factory=list)
    solver_config: SolverConfig = Field(default_factory=SolverConfig)
    axes: list[ParameterSweepAxis] = Field(min_length=1)


class CompareSimulationsRequest(CamelModel):
    simulation_ids: list[str] = Field(min_length=2, max_length=10)
