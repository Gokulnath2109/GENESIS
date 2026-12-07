from typing import Any, Literal

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_reasoning.schemas.analysis import (
    AnalysisStatus,
    ScientificAnalysisRecord,
)
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.variable import ModelAssumption, ScientificVariable


class AnalyzeHypothesisRequest(CamelModel):
    hypothesis_id: str | None = None
    research_id: str | None = None
    analysis_types: list[str] = Field(
        default_factory=lambda: ["symbolic", "numerical", "dimensional", "uncertainty", "sensitivity"]
    )
    variables: list[ScientificVariable] = Field(default_factory=list)
    equations: list[ScientificEquation] = Field(default_factory=list)
    assumptions: list[ModelAssumption] = Field(default_factory=list)
    boundary_conditions: list[str] = Field(default_factory=list)
    target_symbol: str | None = None
    solve_for: str | None = None
    differentiate_wrt: str | None = None
    tolerance: float = Field(default=1e-8, gt=0.0, le=1e-1)


class EvaluateEquationRequest(CamelModel):
    expression: str = Field(min_length=1, max_length=500)
    operation: Literal["simplify", "expand", "factor", "differentiate", "integrate", "solve", "evaluate", "root"] = "evaluate"
    variables: dict[str, float] = Field(default_factory=dict)
    target_symbol: str | None = None
    bounds: tuple[float, float] | None = None
    initial_guess: float | None = None
    tolerance: float = Field(default=1e-8, gt=0.0)


class EvaluateEquationResponse(CamelModel):
    operation: str
    input_expression: str
    result: Any
    converged: bool = True
    tolerance: float | None = None
    steps: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DimensionalCheckRequest(CamelModel):
    expression: str = Field(min_length=1, max_length=500)
    variable_units: dict[str, str] = Field(default_factory=dict)


class SensitivityRequest(CamelModel):
    expression: str = Field(min_length=1, max_length=500)
    nominal_values: dict[str, float]
    variable_units: dict[str, str] = Field(default_factory=dict)
    perturbation_fraction: float = Field(default=0.05, gt=0.0, le=0.5)


class StatisticsRequest(CamelModel):
    method: Literal["descriptive", "pearson", "spearman", "linear_regression", "ttest_ind", "ttest_paired"]
    x: list[float] = Field(min_length=1)
    y: list[float] | None = None
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class AnalysisListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    analyses: list[ScientificAnalysisRecord] = Field(default_factory=list)


class AnalysisSummaryResponse(CamelModel):
    analysis_id: str
    status: AnalysisStatus
    record: ScientificAnalysisRecord
