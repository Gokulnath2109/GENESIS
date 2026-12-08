from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.exceptions import GenesisError
from app.db.models.entities import UserModel
from app.scientific_validation.exceptions import (
    ValidationNotFoundError,
    ValidationTargetNotFoundError,
)
from app.scientific_validation.repositories.validation_repository import (
    ValidationRepository,
)
from app.scientific_validation.schemas import (
    CompareValidationsRequest,
    CompareValidationsResponse,
    CreateValidationRequest,
    CriterionResultListResponse,
    FailureSeverity,
    HumanValidationDecisionRequest,
    OverallRecommendation,
    RevalidateRequest,
    ValidationLevel,
    ValidationListResponse,
    ValidationRunRecord,
    ValidationRunStatus,
    ValidationStatus,
    ValidationStatusResponse,
    ValidationTargetType,
)
from app.scientific_validation.services.validation_service import (
    ScientificValidationService,
)

router = APIRouter(tags=["Scientific Validation"])

_service = ScientificValidationService()
_repo = ValidationRepository()


def _raise_http(exc: Exception) -> None:
    if isinstance(exc, (ValidationNotFoundError, ValidationTargetNotFoundError)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, GenesisError):
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/validations",
    response_model=ValidationRunRecord,
    status_code=status.HTTP_201_CREATED,
)
async def create_validation_run(
    payload: CreateValidationRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationRunRecord:
    try:
        run = _service.create_run_record(payload)
        if payload.auto_run:
            run = await _service.execute_run(db, run, owner_id=current_user.id)
        return await _repo.save_run(db, run, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/validations/{validation_id}/run", response_model=ValidationRunRecord)
async def execute_validation_run(
    validation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationRunRecord:
    try:
        existing = await _repo.get_run(db, validation_id, owner_id=current_user.id)
        executed = await _service.execute_run(db, existing, owner_id=current_user.id)
        return await _repo.save_run(db, executed, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/validations", response_model=ValidationListResponse)
async def list_validations(
    target_type: ValidationTargetType | None = Query(default=None),
    target_id: str | None = Query(default=None),
    recommendation: OverallRecommendation | None = Query(default=None),
    run_status: ValidationRunStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationListResponse:
    vals, total = await _repo.list_runs(
        db,
        owner_id=current_user.id,
        target_type=target_type,
        target_id=target_id,
        status=run_status,
        recommendation=recommendation,
        page=page,
        page_size=page_size,
    )
    return ValidationListResponse(
        total=total,
        page=page,
        page_size=page_size,
        validations=vals,
    )


@router.post("/validations/compare", response_model=CompareValidationsResponse)
async def compare_validations(
    payload: CompareValidationsRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> CompareValidationsResponse:
    try:
        runs = [
            await _repo.get_run(db, vid, owner_id=current_user.id)
            for vid in payload.validation_ids
        ]
        return _service.compare_runs(runs)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/validations/{validation_id}", response_model=ValidationRunRecord)
async def get_validation_run(
    validation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationRunRecord:
    try:
        return await _repo.get_run(db, validation_id, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/validations/{validation_id}/results", response_model=CriterionResultListResponse)
async def get_validation_results(
    validation_id: str,
    level: ValidationLevel | None = Query(default=None),
    criterion_id: str | None = Query(default=None),
    result_status: ValidationStatus | None = Query(default=None, alias="status"),
    severity: FailureSeverity | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> CriterionResultListResponse:
    try:
        run = await _repo.get_run(db, validation_id, owner_id=current_user.id)
        items = run.results
        if level is not None:
            items = [r for r in items if r.level == level]
        if criterion_id is not None:
            items = [r for r in items if r.criterion_id == criterion_id]
        if result_status is not None:
            items = [r for r in items if r.status == result_status]
        if severity is not None:
            items = [r for r in items if r.severity == severity]
        return CriterionResultListResponse(
            validation_id=validation_id,
            total=len(items),
            results=items,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/validations/{validation_id}/status", response_model=ValidationStatusResponse)
async def get_validation_status(
    validation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationStatusResponse:
    try:
        run = await _repo.get_run(db, validation_id, owner_id=current_user.id)
        return ValidationStatusResponse(
            validation_id=run.validation_id,
            status=run.status.value,
            criteria_evaluated=len(run.results),
            overall_recommendation=(
                run.assessment.overall_recommendation.value if run.assessment else None
            ),
            warnings=run.warnings,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.patch("/validations/{validation_id}/review", response_model=ValidationRunRecord)
async def review_validation_run(
    validation_id: str,
    payload: HumanValidationDecisionRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationRunRecord:
    try:
        run = await _repo.get_run(db, validation_id, owner_id=current_user.id)
        updated = _service.apply_human_review(
            run, payload, reviewer_id=current_user.email
        )
        return await _repo.save_run(db, updated, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post(
    "/validations/{validation_id}/revalidate",
    response_model=ValidationRunRecord,
    status_code=status.HTTP_201_CREATED,
)
async def revalidate_run(
    validation_id: str,
    payload: RevalidateRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationRunRecord:
    try:
        prev = await _repo.get_run(db, validation_id, owner_id=current_user.id)
        new_run = _service.create_revalidation_record(prev, payload)
        new_run = await _service.execute_run(db, new_run, owner_id=current_user.id)
        saved_new = await _repo.save_run(db, new_run, owner_id=current_user.id)
        await _repo.mark_superseded(
            db, prev.validation_id, saved_new.validation_id, owner_id=current_user.id
        )
        return saved_new
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get(
    "/validation-targets/{target_type}/{target_id}/history",
    response_model=ValidationListResponse,
)
async def get_target_validation_history(
    target_type: ValidationTargetType,
    target_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ValidationListResponse:
    vals, total = await _repo.list_runs(
        db,
        owner_id=current_user.id,
        target_type=target_type,
        target_id=target_id,
        page=page,
        page_size=page_size,
    )
    return ValidationListResponse(
        total=total,
        page=page,
        page_size=page_size,
        validations=vals,
    )
