from __future__ import annotations

import math
from collections.abc import Mapping

import sympy as sp

from app.scientific_reasoning.engines.symbolic_engine import parse_safe_expression
from app.scientific_reasoning.exceptions import (
    InvalidMathExpressionError,
    UnsupportedMathOperationError,
)
from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    InvalidBoundaryConditionsError,
    InvalidSimulationDomainError,
    InvalidSimulationEquationError,
    NumericalInstabilityError,
    ResourceLimitExceededError,
)
from app.scientific_simulation.schemas.model import (
    BoundaryCondition,
    ModelEquationSpec,
)

_OVERFLOW_THRESHOLD = 1e15


def compile_safe_equations(
    equations: list[ModelEquationSpec],
) -> list[tuple[str, sp.Expr]]:
    cfg = get_simulation_config()
    if len(equations) > cfg.max_equations:
        raise ResourceLimitExceededError(
            f"Equation count ({len(equations)}) exceeds limit of {cfg.max_equations}."
        )
    compiled: list[tuple[str, sp.Expr]] = []
    for eq in equations:
        try:
            expr = parse_safe_expression(eq.expression)
        except (InvalidMathExpressionError, UnsupportedMathOperationError) as exc:
            raise InvalidSimulationEquationError(
                f"Unsafe or invalid equation for '{eq.target}': {exc}"
            ) from exc
        compiled.append((eq.target, expr))
    return compiled


def eval_safe_expr(expr: sp.Expr, values: Mapping[str, float]) -> float:
    subs_map = {sp.Symbol(k): float(v) for k, v in values.items()}
    try:
        res = expr.evalf(subs=subs_map)
    except ZeroDivisionError as exc:
        raise InvalidSimulationDomainError("Division by zero during simulation evaluation.") from exc
    except Exception as exc:
        raise InvalidSimulationDomainError(f"Expression evaluation failed: {exc}") from exc

    if res.has(sp.zoo, sp.nan) or res in (sp.oo, -sp.oo):
        raise InvalidSimulationDomainError("Expression produced undefined or infinite value.")
    if res.has(sp.I) or getattr(res, "is_real", None) is False:
        raise InvalidSimulationDomainError("Expression produced non-real value.")

    val = float(res)
    if not math.isfinite(val):
        raise NumericalInstabilityError("Expression produced NaN or Inf.")
    if abs(val) > _OVERFLOW_THRESHOLD:
        raise NumericalInstabilityError(
            f"Numerical overflow detected (|value|={abs(val):.3e} > {_OVERFLOW_THRESHOLD:.1e})."
        )
    return val


def validate_boundary_conditions(
    state: dict[str, float],
    boundary_conditions: list[BoundaryCondition],
) -> None:
    for bc in boundary_conditions:
        if bc.condition_type in ("dirichlet_unsupported", "neumann_unsupported"):
            raise InvalidBoundaryConditionsError(
                f"PDE boundary condition '{bc.condition_type}' is not supported without a PDE solver."
            )
        if bc.variable not in state:
            continue
        val = state[bc.variable]
        if bc.condition_type == "clamp":
            if bc.min_value is not None and val < bc.min_value:
                state[bc.variable] = bc.min_value
            if bc.max_value is not None and val > bc.max_value:
                state[bc.variable] = bc.max_value
        elif bc.condition_type == "domain_bound":
            if bc.min_value is not None and val < bc.min_value:
                raise InvalidSimulationDomainError(
                    f"State '{bc.variable}'={val} violated lower domain bound {bc.min_value}."
                )
            if bc.max_value is not None and val > bc.max_value:
                raise InvalidSimulationDomainError(
                    f"State '{bc.variable}'={val} violated upper domain bound {bc.max_value}."
                )
