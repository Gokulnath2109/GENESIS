from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.exceptions import GenesisError
from app.db.models.entities import UserModel
from app.experiment_design.exceptions import ExperimentDesignNotFoundError
from app.experiment_design.repositories.experiment_repository import ExperimentRepository
from app.experiment_design.schemas import (
    CompareDesignsRequest,
    CompareDesignsResponse,
    DesignExperimentRequest,
    DesignExperimentResponse,
    DesignStatus,
    ExperimentDesignRecord,
    ExperimentListResponse,
    FeasibilityStatus,
    RefineDesignRequest,
    ReviewDesignRequest,
    SafetyReviewStatus,
    StudyCategory,
)
from app.experiment_design.services.design_evaluation_service import (
    DesignComparisonService,
)
from app.experiment_design.services.experiment_design_service import (
    ExperimentDesignService,
)
from app.experiment_design.services.feasibility_and_safety_service import (
    SafetyReviewService,
)
from app.hypothesis_generation.exceptions import HypothesisNotFoundError
from app.scientific_reasoning.exceptions import AnalysisNotFoundError

router = APIRouter(tags=["Experiment Design"])

_service = ExperimentDesignService()
_repo = ExperimentRepository()
_comparator = DesignComparisonService()
_safety = SafetyReviewService()


def _raise_http(exc: Exception) -> None:
    if isinstance(
        exc,
        (ExperimentDesignNotFoundError, HypothesisNotFoundError, AnalysisNotFoundError),
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, GenesisError):
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/experiments/design",
    response_model=DesignExperimentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def design_experiments(
    payload: DesignExperimentRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> DesignExperimentResponse:
    try:
        resp = await _service.generate_designs(payload, db=db)
        if resp.designs:
            resp.designs = await _repo.save_many(db, resp.designs, owner_id=current_user.id)
        return resp
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/experiments", response_model=ExperimentListResponse)
async def list_experiments(
    hypothesis_id: str | None = Query(default=None),
    research_id: str | None = Query(default=None),
    category: StudyCategory | None = Query(default=None),
    feasibility_status: FeasibilityStatus | None = Query(default=None),
    design_status: DesignStatus | None = Query(default=None, alias="status"),
    safety_status: SafetyReviewStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ExperimentListResponse:
    designs, total = await _repo.list_designs(
        db,
        hypothesis_id=hypothesis_id,
        research_id=research_id,
        category=category,
        feasibility_status=feasibility_status,
        status=design_status,
        safety_status=safety_status,
        page=page,
        page_size=page_size,
    )
    return ExperimentListResponse(
        total=total,
        page=page,
        page_size=page_size,
        designs=designs,
    )


@router.post("/experiments/compare", response_model=CompareDesignsResponse)
async def compare_experiments(
    payload: CompareDesignsRequest,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> CompareDesignsResponse:
    try:
        records = [await _repo.get_design(db, did) for did in payload.design_ids]
        return _comparator.compare(records)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/experiments/{design_id}", response_model=ExperimentDesignRecord)
async def get_experiment(
    design_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ExperimentDesignRecord:
    try:
        return await _repo.get_design(db, design_id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/experiments/{design_id}/refine", response_model=ExperimentDesignRecord)
async def refine_experiment(
    design_id: str,
    payload: RefineDesignRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ExperimentDesignRecord:
    try:
        existing = await _repo.get_design(db, design_id)
        refined = _service.refine_design(existing, payload, updated_by=current_user.email)
        return await _repo.save_design(db, refined, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.patch("/experiments/{design_id}/review", response_model=ExperimentDesignRecord)
async def review_experiment(
    design_id: str,
    payload: ReviewDesignRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ExperimentDesignRecord:
    try:
        existing = await _repo.get_design(db, design_id)
        updated_safety = _safety.apply_review(
            existing.safety_review,
            payload,
            reviewer_id=current_user.email,
        )
        existing.safety_review = updated_safety
        from app.experiment_design.services.design_evaluation_service import (
            DesignEvaluationService,
        )

        existing.evaluation = DesignEvaluationService().evaluate(existing)
        return await _repo.save_design(db, existing, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get(
    "/hypotheses/{hypothesis_id}/experiments",
    response_model=ExperimentListResponse,
)
async def list_hypothesis_experiments(
    hypothesis_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ExperimentListResponse:
    designs, total = await _repo.list_designs(
        db,
        hypothesis_id=hypothesis_id,
        page=page,
        page_size=page_size,
    )
    return ExperimentListResponse(
        total=total,
        page=page,
        page_size=page_size,
        designs=designs,
    )
