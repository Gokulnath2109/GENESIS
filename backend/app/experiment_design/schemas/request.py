from typing import Any

from pydantic import Field

from app.experiment_design.schemas.experiment import StudyCategory
from app.experiment_design.schemas.factors import FactorDefinition
from app.experiment_design.schemas.safety import SafetyReviewStatus
from app.experiment_design.schemas.variables import ExperimentalVariable
from app.schemas.api import CamelModel


class SampleSizeAssumptionsInput(CamelModel):
    analysis_type: str = "two_sample_mean"
    desired_power: float | None = Field(default=None, gt=0.0, lt=1.0)
    alpha: float | None = Field(default=None, gt=0.0, lt=1.0)
    effect_size: float | None = Field(default=None, gt=0.0)
    variance: float | None = Field(default=None, gt=0.0)
    allocation_ratio: float = Field(default=1.0, gt=0.0)
    attrition_rate: float = Field(default=0.0, ge=0.0, lt=1.0)


class DesignExperimentRequest(CamelModel):
    hypothesis_id: str | None = None
    research_id: str | None = None
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    research_question: str | None = None
    domain: str = "general_science"
    preferred_categories: list[StudyCategory] = Field(default_factory=list)
    max_candidates: int = Field(default=3, ge=1, le=5)
    variables: list[ExperimentalVariable] = Field(default_factory=list)
    factors: list[FactorDefinition] = Field(default_factory=list)
    available_resources: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    sample_size_assumptions: SampleSizeAssumptionsInput | None = None
    significance_threshold: float | None = Field(default=None, gt=0.0, lt=1.0)
    random_seed: int | None = None
    allow_fractional_factorial: bool = False
    is_observational_only: bool = False
    original_study_reference: str | None = None


class CompareDesignsRequest(CamelModel):
    design_ids: list[str] = Field(min_length=2, max_length=10)


class RefineDesignRequest(CamelModel):
    change_summary: str = Field(min_length=3, max_length=500)
    additional_variables: list[ExperimentalVariable] = Field(default_factory=list)
    factors: list[FactorDefinition] = Field(default_factory=list)
    available_resources: list[str] = Field(default_factory=list)
    sample_size_assumptions: SampleSizeAssumptionsInput | None = None
    significance_threshold: float | None = Field(default=None, gt=0.0, lt=1.0)
    random_seed: int | None = None


class ReviewDesignRequest(CamelModel):
    safety_status: SafetyReviewStatus | None = None
    ethical_status: SafetyReviewStatus | None = None
    regulatory_status: SafetyReviewStatus | None = None
    review_notes: str | None = None
    reviewer_credentials: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)
