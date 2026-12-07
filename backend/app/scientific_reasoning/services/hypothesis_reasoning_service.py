from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_reasoning.engines import (
    ConstraintEngine,
    DimensionalAnalysisEngine,
    NumericalEngine,
    SensitivityEngine,
    StatisticalEngine,
    SymbolicEngine,
    UncertaintyEngine,
)
from app.scientific_reasoning.engines.symbolic_engine import parse_equation_or_expr
from app.scientific_reasoning.exceptions import (
    DivisionByZeroDomainError,
    InvalidMathDomainError,
    InvalidMathExpressionError,
    InvalidUnitError,
    MissingParameterError,
    SolverNonConvergenceError,
    UnsupportedMathOperationError,
)
from app.scientific_reasoning.schemas.analysis import (
    AnalysisStatus,
    ScientificAnalysisRecord,
)
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.request import AnalyzeHypothesisRequest
from app.scientific_reasoning.schemas.uncertainty import SensitivityResult, UncertaintyResult
from app.scientific_reasoning.schemas.units import UnitCheckResult
from app.scientific_reasoning.schemas.variable import (
    ModelAssumption,
    ScientificVariable,
    VariableRole,
)


def _to_symbol_name(raw_name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw_name.strip())
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"v_{cleaned}"
    return cleaned


class HypothesisReasoningService:
    """Orchestrates symbolic, numerical, dimensional, uncertainty, sensitivity, and constraint reasoning."""

    def __init__(
        self,
        hypothesis_repo: HypothesisRepository | None = None,
        symbolic_engine: SymbolicEngine | None = None,
        numerical_engine: NumericalEngine | None = None,
        dimensional_engine: DimensionalAnalysisEngine | None = None,
        statistical_engine: StatisticalEngine | None = None,
        uncertainty_engine: UncertaintyEngine | None = None,
        sensitivity_engine: SensitivityEngine | None = None,
        constraint_engine: ConstraintEngine | None = None,
    ) -> None:
        self.hypothesis_repo = hypothesis_repo or HypothesisRepository()
        self.symbolic_engine = symbolic_engine or SymbolicEngine()
        self.numerical_engine = numerical_engine or NumericalEngine()
        self.dimensional_engine = dimensional_engine or DimensionalAnalysisEngine()
        self.statistical_engine = statistical_engine or StatisticalEngine()
        self.uncertainty_engine = uncertainty_engine or UncertaintyEngine()
        self.sensitivity_engine = sensitivity_engine or SensitivityEngine()
        self.constraint_engine = constraint_engine or ConstraintEngine()

    async def analyze_hypothesis(
        self,
        request: AnalyzeHypothesisRequest,
        db: AsyncSession | None = None,
    ) -> ScientificAnalysisRecord:
        derivation_steps: list[str] = []
        warnings: list[str] = []
        limitations: list[str] = [
            "Mathematical and dimensional consistency do not establish physical or experimental truth.",
        ]

        hypothesis: HypothesisRecord | None = None
        if request.hypothesis_id and db is not None:
            hypothesis = await self.hypothesis_repo.get_hypothesis(db, request.hypothesis_id)
            derivation_steps.append(
                f"Loaded hypothesis '{hypothesis.hypothesis_id}' ({hypothesis.title}) from Module 07."
            )

        variables = list(request.variables)
        assumptions = list(request.assumptions)
        equations = list(request.equations)

        if hypothesis is not None:
            existing_symbols = {v.symbol for v in variables}
            for hv in hypothesis.variables:
                sym = _to_symbol_name(hv.name)
                if sym not in existing_symbols:
                    try:
                        role = VariableRole(hv.role.upper())
                    except ValueError:
                        role = VariableRole.MODEL_PARAMETER
                    variables.append(
                        ScientificVariable(
                            symbol=sym,
                            name=hv.name,
                            description=hv.description,
                            unit=hv.unit,
                            role=role,
                            source="hypothesis",
                        )
                    )
                    existing_symbols.add(sym)
            for assumption_text in hypothesis.assumptions:
                assumptions.append(
                    ModelAssumption(
                        description=assumption_text,
                        source="hypothesis",
                    )
                )
            if hypothesis.boundary_conditions:
                for bc in hypothesis.boundary_conditions:
                    assumptions.append(
                        ModelAssumption(
                            description=f"Boundary condition: {bc}",
                            source="hypothesis",
                        )
                    )

        research_id = request.research_id or (hypothesis.research_id if hypothesis else None)

        if not equations:
            warnings.append(
                "No mathematical equations were supplied or derivable from the hypothesis; "
                "GENESIS will not fabricate equations."
            )
            return ScientificAnalysisRecord(
                analysis_id=f"sci_{uuid.uuid4().hex[:12]}",
                hypothesis_id=request.hypothesis_id,
                research_id=research_id,
                analysis_types=request.analysis_types,
                status=AnalysisStatus.INSUFFICIENT_PARAMETERS,
                variables=variables,
                equations=[],
                assumptions=assumptions,
                derivation_steps=derivation_steps,
                explanation=(
                    "Cannot perform quantitative reasoning without an explicit mathematical model or equation. "
                    "Supply equations and parameter values to run symbolic, numerical, dimensional, or sensitivity checks."
                ),
                missing_parameters=["equations"],
                warnings=warnings,
                limitations=limitations,
            )

        # Collect known parameter values, units, and uncertainties
        value_map: dict[str, float] = {v.symbol: v.value for v in variables if v.value is not None}
        unit_map: dict[str, str] = {v.symbol: v.unit for v in variables if v.unit}
        unc_map: dict[str, float] = {v.symbol: v.uncertainty for v in variables if v.uncertainty is not None}

        requested = {t.lower() for t in request.analysis_types}
        symbolic_results: dict[str, Any] = {}
        numerical_results: dict[str, Any] = {}
        dimensional_checks: list[UnitCheckResult] = []
        uncertainty_result: UncertaintyResult | None = None
        sensitivity_result: SensitivityResult | None = None
        missing_parameters: list[str] = []
        evaluated_outputs: dict[str, float] = {}
        math_inconsistency_detected = False

        # Extract equation symbols and validate expressions
        all_required_symbols: set[str] = set()
        parsed_equations: list[tuple[ScientificEquation, bool, str | None, str, list[str]]] = []
        for eq in equations:
            try:
                lhs_expr, rhs_expr = parse_equation_or_expr(eq.expression)
                is_eq = rhs_expr is not None
                target_expr = rhs_expr if rhs_expr is not None else lhs_expr
                lhs_name = str(lhs_expr) if is_eq else None
                rhs_str = str(target_expr)
                eq_symbols = sorted(
                    {str(s) for s in target_expr.free_symbols}
                    | ({str(s) for s in lhs_expr.free_symbols} if is_eq else set())
                )
                if not eq.symbols:
                    eq.symbols = eq_symbols
                rhs_symbols = sorted(str(s) for s in target_expr.free_symbols)
                all_required_symbols.update(rhs_symbols)
                parsed_equations.append((eq, is_eq, lhs_name, rhs_str, rhs_symbols))
            except (InvalidMathExpressionError, UnsupportedMathOperationError) as exc:
                math_inconsistency_detected = True
                warnings.append(f"Invalid equation '{eq.name}': {exc}")

        if not parsed_equations:
            return ScientificAnalysisRecord(
                analysis_id=f"sci_{uuid.uuid4().hex[:12]}",
                hypothesis_id=request.hypothesis_id,
                research_id=research_id,
                analysis_types=request.analysis_types,
                status=AnalysisStatus.MATHEMATICAL_INCONSISTENCY,
                variables=variables,
                equations=equations,
                assumptions=assumptions,
                derivation_steps=derivation_steps,
                explanation="All provided equations failed safe mathematical parsing.",
                warnings=warnings,
                limitations=limitations,
            )

        primary_eq, primary_is_eq, primary_lhs, primary_rhs, primary_rhs_symbols = parsed_equations[0]
        derivation_steps.append(f"Parsed primary equation '{primary_eq.name}': {primary_eq.expression}")

        # 1. Symbolic analysis
        if "symbolic" in requested:
            try:
                simp_res, _ = self.symbolic_engine.simplify(primary_rhs)
                symbolic_results["simplified_rhs"] = simp_res
                symbolic_results["symbols"] = primary_rhs_symbols
                derivation_steps.append(f"Simplified RHS symbolically: {simp_res}")
                if request.solve_for:
                    solved_list, _ = self.symbolic_engine.solve_equation(
                        primary_eq.expression, request.solve_for
                    )
                    symbolic_results[f"solved_for_{request.solve_for}"] = solved_list
                    derivation_steps.append(
                        f"Solved '{primary_eq.name}' for '{request.solve_for}': {solved_list}"
                    )
                if request.differentiate_wrt:
                    diff_str, _ = self.symbolic_engine.differentiate(
                        primary_rhs, request.differentiate_wrt
                    )
                    symbolic_results[f"derivative_wrt_{request.differentiate_wrt}"] = diff_str
                    derivation_steps.append(
                        f"Differentiated RHS with respect to '{request.differentiate_wrt}': {diff_str}"
                    )
            except (InvalidMathExpressionError, UnsupportedMathOperationError, InvalidMathDomainError) as exc:
                warnings.append(f"Symbolic analysis issue: {exc}")

        # 2. Dimensional analysis
        if "dimensional" in requested:
            for eq, _, _, _, _ in parsed_equations:
                try:
                    dim_res = self.dimensional_engine.check_equation_consistency(eq.expression, unit_map)
                    dimensional_checks.append(dim_res)
                    derivation_steps.append(
                        f"Dimensional check for '{eq.name}': {dim_res.status} — {dim_res.explanation}"
                    )
                    if dim_res.status == "INCONSISTENT":
                        math_inconsistency_detected = True
                except InvalidUnitError as exc:
                    warnings.append(f"Dimensional check skipped for '{eq.name}': {exc}")
                    dimensional_checks.append(
                        UnitCheckResult(
                            status="UNKNOWN",
                            explanation=str(exc),
                            warnings=[str(exc)],
                        )
                    )

        # Check missing parameters for numerical/uncertainty/sensitivity
        missing_parameters = sorted(sym for sym in all_required_symbols if sym not in value_map)

        # 3. Numerical evaluation
        if "numerical" in requested:
            for eq, _, lhs_name, rhs_str, _ in parsed_equations:
                try:
                    num_val = self.numerical_engine.evaluate(rhs_str, value_map)
                    key = lhs_name or eq.name
                    numerical_results[key] = num_val
                    evaluated_outputs[key] = num_val
                    derivation_steps.append(
                        f"Evaluated '{eq.name}' numerically: {key} = {num_val:.6g}"
                    )
                except MissingParameterError as exc:
                    warnings.append(str(exc))
                except (
                    DivisionByZeroDomainError,
                    InvalidMathDomainError,
                    SolverNonConvergenceError,
                ) as exc:
                    math_inconsistency_detected = True
                    warnings.append(f"Numerical evaluation failed for '{eq.name}': {exc}")

        # 4. Uncertainty propagation
        if "uncertainty" in requested:
            try:
                uncertainty_result = self.uncertainty_engine.propagate(
                    primary_rhs,
                    value_map,
                    unc_map,
                )
                derivation_steps.append(f"Uncertainty propagation: {uncertainty_result.explanation}")
            except MissingParameterError as exc:
                warnings.append(f"Uncertainty propagation skipped: {exc}")
            except (DivisionByZeroDomainError, InvalidMathDomainError) as exc:
                math_inconsistency_detected = True
                warnings.append(f"Uncertainty propagation failed: {exc}")

        # 5. Sensitivity analysis
        if "sensitivity" in requested:
            try:
                sensitivity_result = self.sensitivity_engine.analyze(
                    primary_rhs,
                    value_map,
                    units=unit_map,
                )
                derivation_steps.append(
                    f"Local sensitivity analysis completed; dominant parameter: {sensitivity_result.dominant_parameter}"
                )
            except MissingParameterError as exc:
                warnings.append(f"Sensitivity analysis skipped: {exc}")
            except (DivisionByZeroDomainError, InvalidMathDomainError) as exc:
                math_inconsistency_detected = True
                warnings.append(f"Sensitivity analysis failed: {exc}")

        # 6. Constraint & consistency evaluation
        constraint_checks = self.constraint_engine.evaluate_constraints(
            variables=variables,
            equations=equations,
            dimensional_checks=dimensional_checks,
            evaluated_outputs=evaluated_outputs,
        )
        failed_critical = [
            c
            for c in constraint_checks
            if c.status == "FAIL"
            and c.category in {"mathematical_validity", "unit_consistency", "physical_constraint"}
        ]
        if failed_critical:
            math_inconsistency_detected = True

        # Determine final status
        if math_inconsistency_detected:
            status = AnalysisStatus.MATHEMATICAL_INCONSISTENCY
        elif missing_parameters and not evaluated_outputs and not symbolic_results and not dimensional_checks:
            status = AnalysisStatus.INSUFFICIENT_PARAMETERS
        elif missing_parameters or any(c.status == "UNKNOWN" for c in dimensional_checks):
            status = AnalysisStatus.PARTIALLY_ANALYZED
        else:
            status = AnalysisStatus.ANALYSIS_COMPLETED

        explanation = (
            f"Completed scientific reasoning with status {status.value}. "
            f"Evaluated {len(parsed_equations)} equation(s) across {len(variables)} variable(s)."
        )
        if missing_parameters:
            explanation += f" Missing numeric values for: {', '.join(missing_parameters)}."
        if failed_critical:
            explanation += f" Detected {len(failed_critical)} critical constraint/consistency failure(s)."

        return ScientificAnalysisRecord(
            analysis_id=f"sci_{uuid.uuid4().hex[:12]}",
            hypothesis_id=request.hypothesis_id,
            research_id=research_id,
            analysis_types=request.analysis_types,
            status=status,
            variables=variables,
            equations=equations,
            assumptions=assumptions,
            symbolic_results=symbolic_results,
            numerical_results=numerical_results,
            dimensional_checks=dimensional_checks,
            uncertainty_results=uncertainty_result,
            sensitivity_results=sensitivity_result,
            constraint_checks=constraint_checks,
            derivation_steps=derivation_steps,
            explanation=explanation,
            missing_parameters=missing_parameters,
            warnings=warnings,
            limitations=limitations,
        )
