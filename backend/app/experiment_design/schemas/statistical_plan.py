from pydantic import Field

from app.schemas.api import CamelModel


class StatisticalAnalysisPlan(CamelModel):
    primary_endpoint: str
    secondary_endpoints: list[str] = Field(default_factory=list)
    hypothesis_tested: str
    outcome_type: str = "continuous"
    proposed_test: str
    module08_method: str | None = None
    secondary_analyses: list[str] = Field(default_factory=list)
    comparison_strategy: str
    covariates: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    missing_data_strategy: str
    multiple_comparison_policy: str
    effect_size_definition: str
    confidence_interval_strategy: str
    significance_threshold: float | None = None
    warnings: list[str] = Field(default_factory=list)
