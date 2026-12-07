from enum import StrEnum

from pydantic import Field

from app.schemas.api import CamelModel


class SampleSizeStatus(StrEnum):
    ESTIMATED = "ESTIMATED"
    INSUFFICIENT_INPUTS = "INSUFFICIENT_INPUTS"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNSUPPORTED_MODEL = "UNSUPPORTED_MODEL"


class SampleSizeSensitivityEntry(CamelModel):
    effect_size: float
    estimated_per_group: int
    estimated_total: int


class SampleSizePlan(CamelModel):
    status: SampleSizeStatus
    method: str
    analysis_type: str
    desired_power: float | None = Field(default=None, gt=0.0, lt=1.0)
    alpha: float | None = Field(default=None, gt=0.0, lt=1.0)
    effect_size: float | None = Field(default=None, gt=0.0)
    variance: float | None = Field(default=None, gt=0.0)
    allocation_ratio: float = Field(default=1.0, gt=0.0)
    attrition_rate: float = Field(default=0.0, ge=0.0, lt=1.0)
    estimated_per_group: int | None = None
    estimated_total: int | None = None
    adjusted_for_attrition: int | None = None
    missing_parameters: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    sensitivity_table: list[SampleSizeSensitivityEntry] = Field(default_factory=list)
    disclosures: list[str] = Field(
        default_factory=lambda: [
            "Prospective sample-size estimate based strictly on stated planning assumptions; not actual observed data."
        ]
    )
