from typing import Any, Literal

from pydantic import Field

from app.schemas.api import CamelModel


class FactorDefinition(CamelModel):
    factor_id: str
    name: str
    symbol: str | None = None
    levels: list[str | float | int] = Field(min_length=1)
    unit: str | None = None
    is_blocking: bool = False


class ExperimentalCondition(CamelModel):
    condition_id: str
    label: str
    factor_values: dict[str, Any] = Field(default_factory=dict)
    is_control: bool = False
    control_type: str | None = None
    replicates: int | None = None


class DOEDesignMatrix(CamelModel):
    doe_method: Literal[
        "full_factorial",
        "two_level_factorial",
        "fractional_factorial",
        "randomized_block",
        "one_factor_at_a_time",
        "response_surface",
        "not_applicable",
    ] = "not_applicable"
    factors: list[FactorDefinition] = Field(default_factory=list)
    combinations: list[dict[str, Any]] = Field(default_factory=list)
    total_runs: int = 0
    is_fractional: bool = False
    alias_disclosure: str | None = None
    interaction_coverage: str = "Not applicable"
    limitations: list[str] = Field(default_factory=list)
