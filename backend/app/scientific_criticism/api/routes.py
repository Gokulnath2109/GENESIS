from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.exceptions import GenesisError
from app.db.models.entities import UserModel
from app.scientific_criticism.exceptions import (
    CriticismNotFoundError,
    ReviewNotFoundError,
    ReviewTargetNotFoundError,
)
from app.scientific_criticism.repositories.review_repository import ReviewRepository
from app.scientific_criticism.schemas import (
    AddRebuttalRequest,
    AssessmentResponse,
    CreateReviewRequest,
    CriticismCategory,
    CriticismListResponse,
    CriticismSeverity,
    DebateHistoryResponse,
    HumanReviewDecisionRequest,
    ReadinessRecommendation,
    ReassessReviewRequest,
    RebuttalRecord,
    ResolutionStatus,
    ReviewerRole,
    ReviewListResponse,
    ReviewStatus,
    ReviewTargetType,
    ScientificReviewRecord,
)
from app.scientific_criticism.services.criticism_service import (
    ScientificCriticismService,
)

router = APIRouter(prefix="/scientific-reviews", tags=["Scientific Criticism"])

_service = ScientificCriticismService()
_repo = ReviewRepository()


def _raise_http(exc: Exception) -> None:
    if isinstance(exc, (ReviewNotFoundError, ReviewTargetNotFoundError, CriticismNotFoundError)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, GenesisError):
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "",
    response_model=ScientificReviewRecord,
    status_code=status.HTTP_201_CREATED,
)
async def create_scientific_review(
    payload: CreateReviewRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReviewRecord:
    try:
        record = _service.create_review_record(payload)
        if payload.auto_run:
            record = await _service.execute_review(db, record, owner_id=current_user.id)
        return await _repo.save_review(db, record, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/{review_id}/run", response_model=ScientificReviewRecord)
async def run_scientific_review(
    review_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReviewRecord:
    try:
        existing = await _repo.get_review(db, review_id, owner_id=current_user.id)
        executed = await _service.execute_review(db, existing, owner_id=current_user.id)
        return await _repo.save_review(db, executed, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("", response_model=ReviewListResponse)
async def list_scientific_reviews(
    target_type: ReviewTargetType | None = Query(default=None),
    target_id: str | None = Query(default=None),
    review_status: ReviewStatus | None = Query(default=None, alias="status"),
    readiness: ReadinessRecommendation | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ReviewListResponse:
    reviews, total = await _repo.list_reviews(
        db,
        owner_id=current_user.id,
        target_type=target_type,
        target_id=target_id,
        status=review_status,
        readiness=readiness,
        page=page,
        page_size=page_size,
    )
    return ReviewListResponse(
        total=total,
        page=page,
        page_size=page_size,
        reviews=reviews,
    )


@router.get("/{review_id}", response_model=ScientificReviewRecord)
async def get_scientific_review(
    review_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReviewRecord:
    try:
        return await _repo.get_review(db, review_id, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{review_id}/criticisms", response_model=CriticismListResponse)
async def list_review_criticisms(
    review_id: str,
    reviewer_role: ReviewerRole | None = Query(default=None),
    severity: CriticismSeverity | None = Query(default=None),
    category: CriticismCategory | None = Query(default=None),
    resolution_status: ResolutionStatus | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> CriticismListResponse:
    try:
        review = await _repo.get_review(db, review_id, owner_id=current_user.id)
        items = review.criticisms
        if reviewer_role is not None:
            items = [c for c in items if c.reviewer_role == reviewer_role]
        if severity is not None:
            items = [c for c in items if c.severity == severity]
        if category is not None:
            items = [c for c in items if c.category == category]
        if resolution_status is not None:
            items = [c for c in items if c.resolution_status == resolution_status]
        return CriticismListResponse(review_id=review_id, total=len(items), criticisms=items)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post(
    "/{review_id}/criticisms/{criticism_id}/rebuttals",
    response_model=RebuttalRecord,
    status_code=status.HTTP_201_CREATED,
)
async def add_criticism_rebuttal(
    review_id: str,
    criticism_id: str,
    payload: AddRebuttalRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> RebuttalRecord:
    try:
        review = await _repo.get_review(db, review_id, owner_id=current_user.id)
        updated = _service.apply_rebuttal(
            review, criticism_id, payload, responder=current_user.email
        )
        saved = await _repo.save_review(db, updated, owner_id=current_user.id)
        return saved.rebuttals[-1]
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{review_id}/debate", response_model=DebateHistoryResponse)
async def get_debate_history(
    review_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> DebateHistoryResponse:
    try:
        review = await _repo.get_review(db, review_id, owner_id=current_user.id)
        unresolved = (
            review.debate_rounds[-1].unresolved_disagreements if review.debate_rounds else []
        )
        return DebateHistoryResponse(
            review_id=review_id,
            rounds=review.debate_rounds,
            unresolved_disagreements=unresolved,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{review_id}/assessment", response_model=AssessmentResponse)
async def get_final_assessment(
    review_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> AssessmentResponse:
    try:
        review = await _repo.get_review(db, review_id, owner_id=current_user.id)
        if review.final_assessment is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Review has not been executed yet; run the review first.",
            )
        return AssessmentResponse(review_id=review_id, assessment=review.final_assessment)
    except HTTPException:
        raise
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.patch("/{review_id}/human-review", response_model=ScientificReviewRecord)
async def record_human_review(
    review_id: str,
    payload: HumanReviewDecisionRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReviewRecord:
    try:
        review = await _repo.get_review(db, review_id, owner_id=current_user.id)
        updated = _service.apply_human_review(
            review, payload, reviewer_id=current_user.email
        )
        return await _repo.save_review(db, updated, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/{review_id}/reassess", response_model=ScientificReviewRecord)
async def reassess_scientific_review(
    review_id: str,
    payload: ReassessReviewRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReviewRecord:
    try:
        review = await _repo.get_review(db, review_id, owner_id=current_user.id)
        updated = await _service.reassess(db, review, payload, owner_id=current_user.id)
        return await _repo.save_review(db, updated, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover
