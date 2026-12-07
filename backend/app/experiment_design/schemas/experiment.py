from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import Field

from app.experiment_design.schemas.factors import (
    DOEDesignMatrix,
    ExperimentalCondition,
    FactorDefinition,
)
from app.experiment_design.schemas.groups import (
    ControlGroupSpec,
    RandomizationPlan,
    ReplicationPlan,
)
from app.experiment_design.schemas.measurements import MeasurementSpec
from app.experiment_design.schemas.safety import SafetyReviewSpec
from app.experiment_design.schemas.sample_size import SampleSizePlan
from app.experiment_design.schemas.statistical_plan import StatisticalAnalysisPlan
from app.experiment_design.schemas.variables import ExperimentalVariable
from app.schemas.api import CamelModel


class StudyCategory(StrEnum):
    CONTROLLED_EXPERIMENT = "CONTROLLED_EXPERIMENT"
    OBSERVATIONAL_STUDY = "OBSERVATIONAL_STUDY"
    COMPARATIVE_STUDY = "COMPARATIVE_STUDY"
    FACTORIAL_DESIGN = "FACTORIAL_DESIGN"
    LONGITUDINAL_STUDY = "LONGITUDINAL_STUDY"
    COMPUTATIONAL_EXPERIMENT = "COMPUTATIONAL_EXPERIMENT"
    REPRODUCIBILITY_STUDY = "REPRODUCIBILITY_STUDY"
    OPTIMIZATION_DESIGN = "OPTIMIZATION_DESIGN"


class DesignStatus(StrEnum):
    DESIGN_COMPLETED = "DESIGN_COMPLETED"
    PARTIALLY_DESIGNED = "PARTIALLY_DESIGNED"
    INSUFFICIENT_HYPOTHESIS = "INSUFFICIENT_HYPOTHESIS"
    MISSING_VARIABLES = "MISSING_VARIABLES"
    MISSING_MEASUREMENT_INFORMATION = "MISSING_MEASUREMENT_INFORMATION"
    NEEDS_SCIENTIFIC_REVIEW = "NEEDS_SCIENTIFIC_REVIEW"
    NEEDS_SAFETY_REVIEW = "NEEDS_SAFETY_REVIEW"
    UNSUPPORTED_STUDY_TYPE = "UNSUPPORTED_STUDY_TYPE"


class FeasibilityStatus(StrEnum):
    FEASIBLE = "FEASIBLE"
    CONDITIONALLY_FEASIBLE = "CONDITIONALLY_FEASIBLE"
    INSUFFICIENT_RESOURCES = "INSUFFICIENT_RESOURCES"
    NEEDS_MORE_INFORMATION = "NEEDS_MORE_INFORMATION"
    NEEDS_EXPERT_REVIEW = "NEEDS_EXPERT_REVIEW"
    NOT_FEASIBLE = "NOT_FEASIBLE"


class FeasibilityAssessment(CamelModel):
    status: FeasibilityStatus
    required_resources: list[str] = Field(default_factory=list)
    unavailable_resources: list[str] = Field(default_factory=list)
    operational_constraints: list[str] = Field(default_factory=list)
    estimated_duration: str | None = None
    reasons: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DesignScoreBreakdown(CamelModel):
    hypothesis_alignment: float = Field(ge=0.0, le=100.0)
    scientific_suitability: float = Field(ge=0.0, le=100.0)
    internal_validity: float = Field(ge=0.0, le=100.0)
    measurement_quality: float = Field(ge=0.0, le=100.0)
    statistical_appropriateness: float = Field(ge=0.0, le=100.0)
    replication_adequacy: float = Field(ge=0.0, le=100.0)
    confounder_management: float = Field(ge=0.0, le=100.0)
    reproducibility: float = Field(ge=0.0, le=100.0)
    feasibility_score: float = Field(ge=0.0, le=100.0)
    safety_readiness: float = Field(ge=0.0, le=100.0)
    overall_design_score: float = Field(ge=0.0, le=100.0)
    formula_explanation: str
    unavailable_dimensions: list[str] = Field(default_factory=list)


class DesignVersionEntry(CamelModel):
    version: int = Field(ge=1)
    change_summary: str
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_by: str = "system"


class DownstreamModulePayload(CamelModel):
    """Structured handoff payloads for Modules 10 (Simulation), 11 (Critique), and 12 (Validation)."""

    simulation_spec: dict[str, Any] = Field(default_factory=dict)
    critique_context: dict[str, Any] = Field(default_factory=dict)
    validation_spec: dict[str, Any] = Field(default_factory=dict)


class ExperimentDesignRecord(CamelModel):
    design_id: str
    research_id: str | None = None
    hypothesis_id: str | None = None
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    source_gap_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)

    title: str
    description: str
    category: StudyCategory
    status: DesignStatus
    version: int = 1
    execution_status: str = "PROPOSED_NOT_EXECUTED"

    research_question: str
    domain: str
    primary_objective: str
    secondary_objectives: list[str] = Field(default_factory=list)
    expected_contribution: str | None = None

    variables: list[ExperimentalVariable] = Field(default_factory=list)
    factors: list[FactorDefinition] = Field(default_factory=list)
    conditions: list[ExperimentalCondition] = Field(default_factory=list)
    doe_matrix: DOEDesignMatrix | None = None
    control_groups: list[ControlGroupSpec] = Field(default_factory=list)
    randomization_plan: RandomizationPlan = Field(default_factory=RandomizationPlan)
    replication_plan: ReplicationPlan | None = None
    sample_size_plan: SampleSizePlan | None = None
    measurements: list[MeasurementSpec] = Field(default_factory=list)
    statistical_plan: StatisticalAnalysisPlan | None = None

    feasibility: FeasibilityAssessment
    safety_review: SafetyReviewSpec = Field(default_factory=SafetyReviewSpec)
    evaluation: DesignScoreBreakdown
    downstream: DownstreamModulePayload = Field(default_factory=DownstreamModulePayload)

    assumptions: list[str] = Field(default_factory=list)
    confounders_and_biases: list[str] = Field(default_factory=list)
    falsification_criteria: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    version_history: list[DesignVersionEntry] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
