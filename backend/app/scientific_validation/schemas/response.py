from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_validation.schemas.validation import (
    CriterionResult,
    ValidationRunRecord,
)


class ValidationListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    validations: list[ValidationRunRecord] = Field(default_factory=list)


class CriterionResultListResponse(CamelModel):
    validation_id: str
    total: int
    results: list[CriterionResult] = Field(default_factory=list)


class ValidationStatusResponse(CamelModel):
    validation_id: str
    status: str
    criteria_evaluated: int
    overall_recommendation: str | None = None
    warnings: list[str] = Field(default_factory=list)


class ValidationComparisonEntry(CamelModel):
    validation_id: str
    version: int
    target_id: str
    overall_recommendation: str | None = None
    passed_count: int = 0
    failed_count: int = 0
    blocking_count: int = 0


class CompareValidationsResponse(CamelModel):
    entries: list[ValidationComparisonEntry] = Field(default_factory=list)
    comparison_notes: list[str] = Field(default_factory=list)
