from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_reporting.schemas.report import (
    ReportVersionEntry,
    ScientificReportRecord,
)


class ReportListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    reports: list[ScientificReportRecord] = Field(default_factory=list)


class ReportVersionsResponse(CamelModel):
    report_id: str
    current_version: int
    versions: list[ReportVersionEntry] = Field(default_factory=list)


class VersionCompareResponse(CamelModel):
    report_id: str
    version_a: int
    version_b: int
    differences: list[str] = Field(default_factory=list)
