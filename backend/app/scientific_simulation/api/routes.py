from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.exceptions import GenesisError
from app.db.models.entities import UserModel
from app.experiment_design.exceptions import ExperimentDesignNotFoundError
from app.scientific_reasoning.exceptions import AnalysisNotFoundError
from app.scientific_simulation.exceptions import (
    SimulationModelNotFoundError,
    SimulationNotFoundError,
)
from app.scientific_simulation.repositories.simulation_repository import (
    SimulationRepository,
)
from app.scientific_simulation.schemas import (
    CompareSimulationsRequest,
    CompareSimulationsResponse,
    CreateSimulationRequest,
    ModelCategory,
    ParameterSweepRequest,
    ReproducibilityMetadata,
    SimulationJobRecord,
    SimulationListResponse,
    SimulationModelSpec,
    SimulationResultsPageResponse,
    SimulationStatus,
    SimulationStatusResponse,
)
from app.scientific_simulation.services import (
    SimulationComparisonService,
    SimulationService,
)

router = APIRouter(prefix="/simulations", tags=["Scientific Simulation"])

_service = SimulationService()
_repo = SimulationRepository()
_comparator = SimulationComparisonService()


def _raise_http(exc: Exception) -> None:
    if isinstance(
        exc,
        (
            SimulationModelNotFoundError,
            SimulationNotFoundError,
            AnalysisNotFoundError,
            ExperimentDesignNotFoundError,
        ),
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, GenesisError):
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/models",
    response_model=SimulationModelSpec,
    status_code=status.HTTP_201_CREATED,
)
async def register_simulation_model(
    payload: SimulationModelSpec,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationModelSpec:
    try:
        return await _repo.save_model(db, payload, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post(
    "",
    response_model=SimulationJobRecord,
    status_code=status.HTTP_201_CREATED,
)
async def create_simulation(
    payload: CreateSimulationRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationJobRecord:
    try:
        async def _loader(mid: str):
            return await _repo.get_model(db, mid)

        job = await _service.execute_simulation(payload, db=db, model_loader=_loader)
        return await _repo.save_job(db, job, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("", response_model=SimulationListResponse)
async def list_simulations(
    model_id: str | None = Query(default=None),
    hypothesis_id: str | None = Query(default=None),
    experiment_design_id: str | None = Query(default=None),
    category: ModelCategory | None = Query(default=None),
    sim_status: SimulationStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationListResponse:
    sims, total = await _repo.list_jobs(
        db,
        owner_id=current_user.id,
        model_id=model_id,
        hypothesis_id=hypothesis_id,
        experiment_design_id=experiment_design_id,
        category=category,
        status=sim_status,
        page=page,
        page_size=page_size,
    )
    return SimulationListResponse(
        total=total,
        page=page,
        page_size=page_size,
        simulations=sims,
    )


@router.post("/compare", response_model=CompareSimulationsResponse)
async def compare_simulations(
    payload: CompareSimulationsRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> CompareSimulationsResponse:
    try:
        jobs = [
            await _repo.get_job(db, sid, owner_id=current_user.id)
            for sid in payload.simulation_ids
        ]
        return _comparator.compare(jobs)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post(
    "/parameter-sweep",
    response_model=SimulationJobRecord,
    status_code=status.HTTP_201_CREATED,
)
async def run_parameter_sweep(
    payload: ParameterSweepRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationJobRecord:
    try:
        async def _loader(mid: str):
            return await _repo.get_model(db, mid)

        job = await _service.execute_sweep(payload, db=db, model_loader=_loader)
        return await _repo.save_job(db, job, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{simulation_id}", response_model=SimulationJobRecord)
async def get_simulation(
    simulation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationJobRecord:
    try:
        return await _repo.get_job(db, simulation_id, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{simulation_id}/results", response_model=SimulationResultsPageResponse)
async def get_simulation_results(
    simulation_id: str,
    run_index: int = Query(default=0, ge=0),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=2000),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationResultsPageResponse:
    try:
        return await _repo.get_paginated_results(
            db,
            simulation_id,
            run_index=run_index,
            offset=offset,
            limit=limit,
            owner_id=current_user.id,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{simulation_id}/status", response_model=SimulationStatusResponse)
async def get_simulation_status(
    simulation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationStatusResponse:
    try:
        job = await _repo.get_job(db, simulation_id, owner_id=current_user.id)
        return SimulationStatusResponse(
            simulation_id=job.simulation_id,
            status=job.status,
            completed_runs=job.progress_completed_runs,
            failed_runs=job.progress_failed_runs,
            total_planned_runs=job.total_planned_runs,
            errors=job.errors,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/{simulation_id}/cancel", response_model=SimulationJobRecord)
async def cancel_simulation(
    simulation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> SimulationJobRecord:
    try:
        return await _repo.cancel_job(db, simulation_id, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{simulation_id}/reproducibility", response_model=ReproducibilityMetadata)
async def get_simulation_reproducibility(
    simulation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ReproducibilityMetadata:
    try:
        job = await _repo.get_job(db, simulation_id, owner_id=current_user.id)
        return job.reproducibility
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover
