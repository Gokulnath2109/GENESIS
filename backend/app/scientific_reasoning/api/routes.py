from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.exceptions import GenesisError
from app.db.models.entities import UserModel
from app.hypothesis_generation.exceptions import HypothesisNotFoundError
from app.scientific_reasoning.engines import (
    DimensionalAnalysisEngine,
    NumericalEngine,
    SensitivityEngine,
    StatisticalEngine,
    SymbolicEngine,
)
from app.scientific_reasoning.exceptions import AnalysisNotFoundError
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas import (
    AnalysisListResponse,
    AnalysisStatus,
    AnalysisSummaryResponse,
    AnalyzeHypothesisRequest,
    DimensionalCheckRequest,
    EvaluateEquationRequest,
    EvaluateEquationResponse,
    ScientificAnalysisRecord,
    SensitivityRequest,
    SensitivityResult,
    StatisticalAnalysisResult,
    StatisticsRequest,
    UnitCheckResult,
)
from app.scientific_reasoning.services.hypothesis_reasoning_service import (
    HypothesisReasoningService,
)

router = APIRouter(prefix="/scientific-reasoning", tags=["Scientific Reasoning"])

_service = HypothesisReasoningService()
_repo = AnalysisRepository()
_symbolic = SymbolicEngine()
_numerical = NumericalEngine()
_dimensional = DimensionalAnalysisEngine()
_sensitivity = SensitivityEngine()
_statistics = StatisticalEngine()


def _raise_http_for_error(exc: Exception) -> None:
    if isinstance(exc, (AnalysisNotFoundError, HypothesisNotFoundError)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, GenesisError):
        raise HTTPException(
            status_code=exc.status_code, detail=exc.detail
        ) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/analyze",
    response_model=AnalysisSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def analyze_hypothesis(
    payload: AnalyzeHypothesisRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> AnalysisSummaryResponse:
    try:
        record = await _service.analyze_hypothesis(payload, db=db)
        saved = await _repo.save_analysis(db, record, owner_id=current_user.id)
        return AnalysisSummaryResponse(
            analysis_id=saved.analysis_id,
            status=saved.status,
            record=saved,
        )
    except Exception as exc:
        _raise_http_for_error(exc)
        raise  # pragma: no cover


@router.get("/analyses", response_model=AnalysisListResponse)
async def list_analyses(
    hypothesis_id: str | None = Query(default=None),
    research_id: str | None = Query(default=None),
    analysis_status: AnalysisStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> AnalysisListResponse:
    analyses, total = await _repo.list_analyses(
        db,
        hypothesis_id=hypothesis_id,
        research_id=research_id,
        status=analysis_status,
        page=page,
        page_size=page_size,
    )
    return AnalysisListResponse(
        total=total,
        page=page,
        page_size=page_size,
        analyses=analyses,
    )


@router.get("/analyses/{analysis_id}", response_model=ScientificAnalysisRecord)
async def get_analysis(
    analysis_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ScientificAnalysisRecord:
    try:
        return await _repo.get_analysis(db, analysis_id)
    except Exception as exc:
        _raise_http_for_error(exc)
        raise  # pragma: no cover


@router.post("/equations/evaluate", response_model=EvaluateEquationResponse)
async def evaluate_equation(
    payload: EvaluateEquationRequest,
    _: UserModel = Depends(get_current_user),
) -> EvaluateEquationResponse:
    try:
        op = payload.operation
        if op == "simplify":
            result_str, steps = _symbolic.simplify(payload.expression)
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=result_str,
                steps=steps,
            )
        if op == "expand":
            result_str, steps = _symbolic.expand(payload.expression)
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=result_str,
                steps=steps,
            )
        if op == "factor":
            result_str, steps = _symbolic.factor(payload.expression)
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=result_str,
                steps=steps,
            )
        if op == "differentiate":
            if not payload.target_symbol:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="target_symbol is required for differentiation.",
                )
            result_str, steps = _symbolic.differentiate(payload.expression, payload.target_symbol)
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=result_str,
                steps=steps,
            )
        if op == "integrate":
            if not payload.target_symbol:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="target_symbol is required for integration.",
                )
            result_str, steps = _symbolic.integrate(payload.expression, payload.target_symbol)
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=result_str,
                steps=steps,
            )
        if op == "solve":
            if not payload.target_symbol:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="target_symbol is required for solving.",
                )
            sols, steps = _symbolic.solve_equation(payload.expression, payload.target_symbol)
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=sols,
                steps=steps,
            )
        if op == "root":
            if not payload.target_symbol:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="target_symbol is required for root finding.",
                )
            root_res = _numerical.find_root(
                payload.expression,
                target=payload.target_symbol,
                values=payload.variables,
                bounds=payload.bounds,
                initial_guess=payload.initial_guess if payload.initial_guess is not None else 1.0,
                tolerance=payload.tolerance,
            )
            return EvaluateEquationResponse(
                operation=op,
                input_expression=payload.expression,
                result=root_res["root"],
                converged=bool(root_res["converged"]),
                tolerance=root_res.get("tolerance"),
                steps=[f"Method: {root_res['method']}, iterations: {root_res['iterations']}"],
            )

        # Default: numerical evaluate
        num_val = _numerical.evaluate(payload.expression, payload.variables)
        return EvaluateEquationResponse(
            operation=op,
            input_expression=payload.expression,
            result=num_val,
            converged=True,
            tolerance=payload.tolerance,
            steps=["Evaluated expression numerically"],
        )
    except HTTPException:
        raise
    except Exception as exc:
        _raise_http_for_error(exc)
        raise  # pragma: no cover


@router.post("/dimensional-analysis", response_model=UnitCheckResult)
async def check_dimensional_analysis(
    payload: DimensionalCheckRequest,
    _: UserModel = Depends(get_current_user),
) -> UnitCheckResult:
    try:
        return _dimensional.check_equation_consistency(
            payload.expression,
            payload.variable_units,
        )
    except Exception as exc:
        _raise_http_for_error(exc)
        raise  # pragma: no cover


@router.post("/sensitivity", response_model=SensitivityResult)
async def run_sensitivity_analysis(
    payload: SensitivityRequest,
    _: UserModel = Depends(get_current_user),
) -> SensitivityResult:
    try:
        return _sensitivity.analyze(
            payload.expression,
            nominal_values=payload.nominal_values,
            perturbation_fraction=payload.perturbation_fraction,
            units=payload.variable_units,
        )
    except Exception as exc:
        _raise_http_for_error(exc)
        raise  # pragma: no cover


@router.post("/statistics", response_model=StatisticalAnalysisResult)
async def run_statistical_analysis(
    payload: StatisticsRequest,
    _: UserModel = Depends(get_current_user),
) -> StatisticalAnalysisResult:
    try:
        return _statistics.analyze(
            method=payload.method,
            x=payload.x,
            y=payload.y,
            alpha=payload.alpha,
        )
    except Exception as exc:
        _raise_http_for_error(exc)
        raise  # pragma: no cover
