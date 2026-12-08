from datetime import UTC, datetime
from typing import Any

from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_reporting.schemas.enums import (
    CitationStyle,
    ContentBlockType,
    ExportFormat,
    HumanReportReviewStatus,
    ReportCategory,
    ReportStatus,
    ReportValidationStatus,
)


class CitationEntry(CamelModel):
    citation_key: str
    source_type: str  # paper | document | hypothesis | math_analysis | experiment | simulation | review | validation
    source_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    url: str | None = None
    formatted_text: str
    metadata_complete: bool = True
    warnings: list[str] = Field(default_factory=list)


class ReportTable(CamelModel):
    table_id: str
    title: str
    columns: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    units: dict[str, str] = Field(default_factory=dict)
    source_references: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ReportFigure(CamelModel):
    figure_id: str
    title: str
    caption: str
    chart_type: str  # line | bar | sensitivity
    x_label: str
    y_label: str
    is_simulated_data: bool = True
    series: dict[str, list[float]] = Field(default_factory=dict)
    x_values: list[float] = Field(default_factory=list)
    source_reference: str
    image_ref: str | None = None  # generated storage filename (PNG)
    svg_content: str | None = None
    limitations: list[str] = Field(default_factory=list)


class ContentBlock(CamelModel):
    block_id: str
    block_type: ContentBlockType
    text: str | None = None
    items: list[str] = Field(default_factory=list)
    equation_latex: str | None = None
    table_id: str | None = None
    figure_id: str | None = None
    citation_keys: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReportSection(CamelModel):
    section_id: str
    heading: str
    section_type: str
    order: int = 1
    blocks: list[ContentBlock] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    citation_keys: list[str] = Field(default_factory=list)
    figure_ids: list[str] = Field(default_factory=list)
    table_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    subsections: list["ReportSection"] = Field(default_factory=list)


class ReportValidationResult(CamelModel):
    status: ReportValidationStatus
    checks_passed: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ExportRecord(CamelModel):
    export_id: str
    format: ExportFormat
    filename: str
    mime_type: str
    size_bytes: int
    storage_key: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ReportVersionEntry(CamelModel):
    version: int = Field(ge=1)
    change_summary: str
    source_versions: dict[str, str] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_by: str = "system"


class HumanReportReviewDecision(CamelModel):
    status: HumanReportReviewStatus = HumanReportReviewStatus.NOT_REVIEWED
    reviewer_id: str | None = None
    reviewed_at: datetime | None = None
    comments: str | None = None


class DownstreamReportPayload(CamelModel):
    """Structured metadata for Module 14 (Research Memory) and Module 16 (Benchmarking)."""

    memory_handoff: dict[str, Any] = Field(default_factory=dict)
    benchmarking_handoff: dict[str, Any] = Field(default_factory=dict)


class ScientificReportRecord(CamelModel):
    report_id: str
    title: str
    category: ReportCategory
    template_id: str
    template_version: str = "1.0.0"
    citation_style: CitationStyle = CitationStyle.APA7
    status: ReportStatus = ReportStatus.GENERATED
    version: int = 1

    research_id: str | None = None
    research_question: str | None = None
    domain: str = "general_science"

    hypothesis_ids: list[str] = Field(default_factory=list)
    gap_ids: list[str] = Field(default_factory=list)
    mathematical_analysis_ids: list[str] = Field(default_factory=list)
    experiment_design_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    review_ids: list[str] = Field(default_factory=list)
    validation_ids: list[str] = Field(default_factory=list)
    paper_ids: list[str] = Field(default_factory=list)

    sections: list[ReportSection] = Field(default_factory=list)
    citations: list[CitationEntry] = Field(default_factory=list)
    tables: list[ReportTable] = Field(default_factory=list)
    figures: list[ReportFigure] = Field(default_factory=list)

    validation_result: ReportValidationResult | None = None
    exports: list[ExportRecord] = Field(default_factory=list)
    human_review: HumanReportReviewDecision = Field(default_factory=HumanReportReviewDecision)
    version_history: list[ReportVersionEntry] = Field(default_factory=list)
    downstream: DownstreamReportPayload = Field(default_factory=DownstreamReportPayload)

    warnings: list[str] = Field(default_factory=list)
    unavailable_modules: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
