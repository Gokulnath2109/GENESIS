from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.models.entities import UserModel
from app.db.session import get_db_session
from app.hypothesis_generation.repositories.hypothesis_repository import (
    HypothesisRepository,
)
from app.hypothesis_generation.schemas import (
    GenerateHypothesesRequest,
    GenerateHypothesesResponse,
    HypothesisCategory,
    HypothesisListResponse,
    HypothesisRecord,
    HypothesisReviewStatus,
    RefineHypothesisRequest,
    ReviewHypothesisRequest,
)
from app.hypothesis_generation.services.hypothesis_generation_service import (
    HypothesisGenerationService,
)
from app.hypothesis_generation.services.hypothesis_refinement_service import (
    HypothesisRefinementService,
)
from app.hypothesis_generation.services.hypothesis_validation_service import (
    HypothesisValidationService,
)

router = APIRouter(tags=["Hypothesis Generation"])


def get_hypothesis_service() -> HypothesisGenerationService:
    return HypothesisGenerationService()


@router.post("/hypotheses/generate", response_model=GenerateHypothesesResponse)
async def generate_hypotheses(
    payload: GenerateHypothesesRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
    service: HypothesisGenerationService = Depends(get_hypothesis_service),
) -> GenerateHypothesesResponse:
    return await service.generate(db, payload, owner_id=user.id, persist=True)


@router.get("/hypotheses", response_model=HypothesisListResponse)
async def list_hypotheses(
    research_id: str | None = None,
    domain: str | None = None,
    category: HypothesisCategory | None = None,
    gap_id: str | None = None,
    min_score: float | None = Query(default=None, ge=0.0, le=100.0),
    review_status: HypothesisReviewStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> HypothesisListResponse:
    total, items = await HypothesisRepository().list_hypotheses(
        db,
        owner_id=user.id,
        research_id=research_id,
        domain=domain,
        category=category,
        gap_id=gap_id,
        min_score=min_score,
        review_status=review_status,
        page=page,
        page_size=page_size,
    )
    return HypothesisListResponse(total=total, page=page, page_size=page_size, hypotheses=items)


@router.get("/hypotheses/{hypothesis_id}", response_model=HypothesisRecord)
async def get_hypothesis(
    hypothesis_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> HypothesisRecord:
    return await HypothesisRepository().get_hypothesis(db, hypothesis_id)


@router.get("/research-gaps/{gap_id}/hypotheses", response_model=list[HypothesisRecord])
async def get_hypotheses_for_gap(
    gap_id: str,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> list[HypothesisRecord]:
    _, items = await HypothesisRepository().list_hypotheses(
        db, owner_id=user.id, gap_id=gap_id, page=1, page_size=50
    )
    return items


@router.patch("/hypotheses/{hypothesis_id}/review", response_model=HypothesisRecord)
async def review_hypothesis(
    hypothesis_id: str,
    payload: ReviewHypothesisRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> HypothesisRecord:
    repo = HypothesisRepository()
    existing = await repo.get_hypothesis(db, hypothesis_id)
    HypothesisValidationService().assert_valid_transition(existing.review_status, payload.status)
    return await repo.update_review(
        db,
        hypothesis_id=hypothesis_id,
        status=payload.status,
        notes=payload.notes,
        reviewed_by=user.email,
    )


@router.post("/hypotheses/{hypothesis_id}/refine", response_model=HypothesisRecord)
async def refine_hypothesis(
    hypothesis_id: str,
    payload: RefineHypothesisRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> HypothesisRecord:
    repo = HypothesisRepository()
    existing = await repo.get_hypothesis(db, hypothesis_id)
    refined = HypothesisRefinementService().refine(
        existing, payload, refined_by=user.email
    )
    saved = await repo.upsert_hypotheses(db, [refined], owner_id=user.id)
    return saved[0]
