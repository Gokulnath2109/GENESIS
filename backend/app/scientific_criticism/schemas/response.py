from pydantic import Field

from app.schemas.api import CamelModel
from app.scientific_criticism.schemas.assessment import FinalAssessment
from app.scientific_criticism.schemas.criticism import (
    CriticismRecord,
    DebateRoundRecord,
)
from app.scientific_criticism.schemas.review import ScientificReviewRecord


class ReviewListResponse(CamelModel):
    total: int
    page: int
    page_size: int
    reviews: list[ScientificReviewRecord] = Field(default_factory=list)


class CriticismListResponse(CamelModel):
    review_id: str
    total: int
    criticisms: list[CriticismRecord] = Field(default_factory=list)


class DebateHistoryResponse(CamelModel):
    review_id: str
    rounds: list[DebateRoundRecord] = Field(default_factory=list)
    unresolved_disagreements: list[str] = Field(default_factory=list)


class AssessmentResponse(CamelModel):
    review_id: str
    assessment: FinalAssessment
