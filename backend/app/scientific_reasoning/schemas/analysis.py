from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.uncertainty import (
    SensitivityResult,
    UncertaintyResult,
)
from app.scientific_reasoning.schemas.units import UnitCheckResult
from app.scientific_reasoning.schemas.variable import ModelAssumption, ScientificVariable


class AnalysisStatus(StrEnum):
    ANALYSIS_COMPLETED = "ANALYSIS_COMPLETED"
    PARTIALLY_ANALYZED = "PARTIALLY_ANALYZED"
    INSUFFICIENT_PARAMETERS = "INSUFFICIENT_PARAMETERS"
    REQUIRES_UNIT_INFORMATION = "REQUIRES_UNIT_INFORMATION"
    UNSUPPORTED_MODEL = "UNSUPPORTED_MODEL"
    MATHEMATICAL_INCONSISTENCY = "MATHEMATICAL_INCONSISTENCY"
    ANALYSIS_FAILED = "ANALYSIS_FAILED"


class ConstraintCheckResult(CamelModel):
    constraint_name: str
    category: Literal["mathematical_validity", "unit_consistency", "physical_constraint", "domain_assumption"]
    status: Literal["PASS", "FAIL", "UNKNOWN"]
    explanation: str


class StatisticalAnalysisResult(CamelModel):
    method: str
    sample_size: int
    summary_stats: dict[str, float] = Field(default_factory=dict)
    test_statistic: float | None = None
    degrees_of_freedom: float | None = None
    p_value: float | None = None
    effect_size: float | None = None
    confidence_interval: tuple[float, float] | None = None
    assumption_checks: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ScientificAnalysisRecord(CamelModel):
    analysis_id: str
    hypothesis_id: str | None = None
    research_id: str | None = None
    analysis_types: list[str] = Field(default_factory=list)
    status: AnalysisStatus
    variables: list[ScientificVariable] = Field(default_factory=list)
    equations: list[ScientificEquation] = Field(default_factory=list)
    assumptions: list[ModelAssumption] = Field(default_factory=list)
    symbolic_results: dict[str, Any] = Field(default_factory=dict)
    numerical_results: dict[str, Any] = Field(default_factory=dict)
    dimensional_checks: list[UnitCheckResult] = Field(default_factory=list)
    statistical_results: StatisticalAnalysisResult | None = None
    uncertainty_results: UncertaintyResult | None = None
    sensitivity_results: SensitivityResult | None = None
    constraint_checks: list[ConstraintCheckResult] = Field(default_factory=list)
    derivation_steps: list[str] = Field(default_factory=list)
    explanation: str
    missing_parameters: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
