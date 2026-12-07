from pydantic import Field

from app.experiment_design.schemas.experiment import (
    DesignStatus,
    ExperimentDesignRecord,
)
from app.schemas.api import CamelModel


class DesignExperimentResponse(CamelModel):
    status: DesignStatus
    total_candidates: int
    designs: list[ExperimentDesignRecord] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ExperimentListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    designs: list[ExperimentDesignRecord] = Field(default_factory=list)


class DesignComparisonEntry(CamelModel):
    design_id: str
    title: str
    category: str
    overall_design_score: float
    feasibility_status: str
    safety_status: str
    estimated_total_sample_size: int | None = None
    warnings_count: int


class CompareDesignsResponse(CamelModel):
    designs: list[DesignComparisonEntry] = Field(default_factory=list)
    recommended_design_id: str | None = None
    comparison_notes: list[str] = Field(default_factory=list)
