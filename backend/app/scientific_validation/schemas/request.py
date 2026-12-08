from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_validation.schemas.enums import (
    HumanValidationStatus,
    ValidationLevel,
    ValidationTargetType,
)
from app.scientific_validation.schemas.validation import (
    ScientificClaimInput,
    StatisticalDataInput,
)


class CreateValidationRequest(CamelModel):
    target_type: ValidationTargetType
    target_id: str = Field(min_length=1)
    hypothesis_ids: list[str] = Field(default_factory=list)
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    experiment_design_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    review_ids: list[str] = Field(default_factory=list)
    research_id: str | None = None
    scope: str = "Scoped validation of supplied scientific artifacts."
    requested_levels: list[ValidationLevel] = Field(default_factory=list)
    claims: list[ScientificClaimInput] = Field(default_factory=list)
    statistical_inputs: list[StatisticalDataInput] = Field(default_factory=list)
    experimental_observations: dict[str, list[float]] | None = None
    auto_run: bool = False


class HumanValidationDecisionRequest(CamelModel):
    status: HumanValidationStatus
    comments: str | None = None


class CompareValidationsRequest(CamelModel):
    validation_ids: list[str] = Field(min_length=2, max_length=10)


class RevalidateRequest(CamelModel):
    reason: str = Field(min_length=3, max_length=500)
    requested_levels: list[ValidationLevel] = Field(default_factory=list)
    experimental_observations: dict[str, list[float]] | None = None
