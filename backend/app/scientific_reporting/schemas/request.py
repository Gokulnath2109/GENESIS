from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_reporting.schemas.enums import (
    CitationStyle,
    ExportFormat,
    HumanReportReviewStatus,
    ReportCategory,
)
from app.scientific_reporting.schemas.report import CitationEntry, ContentBlock


class GenerateReportRequest(CamelModel):
    category: ReportCategory = ReportCategory.INTEGRATED_RESEARCH
    title: str | None = None
    research_id: str | None = None
    research_question: str | None = None
    domain: str = "general_science"
    citation_style: CitationStyle = CitationStyle.APA7
    template_id: str | None = None

    hypothesis_ids: list[str] = Field(default_factory=list)
    gap_ids: list[str] = Field(default_factory=list)
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    experiment_design_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    review_ids: list[str] = Field(default_factory=list)
    validation_ids: list[str] = Field(default_factory=list)
    external_citations: list[CitationEntry] = Field(default_factory=list)

    included_sections: list[str] = Field(default_factory=list)
    generate_figures: bool = True


class UpdateSectionRequest(CamelModel):
    heading: str | None = None
    blocks: list[ContentBlock] = Field(min_length=1)
    change_summary: str = Field(min_length=3, max_length=300)


class ExportReportRequest(CamelModel):
    format: ExportFormat = ExportFormat.MARKDOWN
    filename_prefix: str | None = None


class ReviewReportRequest(CamelModel):
    status: HumanReportReviewStatus
    comments: str | None = None
