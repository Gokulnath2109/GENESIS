from datetime import datetime
from enum import StrEnum

from pydantic import Field

from app.schemas.api import CamelModel


class SafetyReviewStatus(StrEnum):
    NOT_ASSESSED = "NOT_ASSESSED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED_BY_AUTHORIZED_REVIEWER = "APPROVED_BY_AUTHORIZED_REVIEWER"
    REJECTED = "REJECTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class RiskCategory(StrEnum):
    HUMAN_SUBJECTS = "HUMAN_SUBJECTS"
    ANIMAL = "ANIMAL"
    BIOSAFETY = "BIOSAFETY"
    CHEMICAL = "CHEMICAL"
    ELECTRICAL = "ELECTRICAL"
    RADIATION = "RADIATION"
    ENVIRONMENTAL = "ENVIRONMENTAL"
    COMPUTATIONAL_ONLY = "COMPUTATIONAL_ONLY"
    GENERAL_LAB = "GENERAL_LAB"


class SafetyReviewSpec(CamelModel):
    safety_status: SafetyReviewStatus = SafetyReviewStatus.REVIEW_REQUIRED
    ethical_status: SafetyReviewStatus = SafetyReviewStatus.NOT_ASSESSED
    regulatory_status: SafetyReviewStatus = SafetyReviewStatus.NOT_ASSESSED
    risk_categories: list[RiskCategory] = Field(default_factory=list)
    identified_hazards: list[str] = Field(default_factory=list)
    mitigation_requirements: list[str] = Field(default_factory=list)
    required_approvals: list[str] = Field(default_factory=list)
    supervision_requirements: list[str] = Field(default_factory=list)
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_notes: str | None = None
    review_rationale: str = "Automated screening only; human authorization required before execution."
