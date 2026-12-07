from pydantic import Field

from app.schemas.api import CamelModel


class UncertaintyResult(CamelModel):
    value: float
    standard_uncertainty: float | None = None
    relative_uncertainty_percent: float | None = None
    method: str
    assumptions: list[str] = Field(default_factory=list)
    missing_uncertainties: list[str] = Field(default_factory=list)
    explanation: str


class SensitivityEntry(CamelModel):
    symbol: str
    partial_derivative: str | None = None
    local_sensitivity: float | None = None
    normalized_elasticity: float | None = None
    perturbed_low: float | None = None
    perturbed_high: float | None = None
    unit: str | None = None


class SensitivityResult(CamelModel):
    method: str
    scope_note: str = "Local sensitivity around nominal point; not a global sensitivity analysis."
    baseline_output: float
    entries: list[SensitivityEntry] = Field(default_factory=list)
    dominant_parameter: str | None = None
    limitations: list[str] = Field(default_factory=list)
