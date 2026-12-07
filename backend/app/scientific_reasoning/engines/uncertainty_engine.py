from __future__ import annotations

import math
from collections.abc import Mapping

import sympy as sp

from app.scientific_reasoning.engines.symbolic_engine import parse_equation_or_expr
from app.scientific_reasoning.exceptions import (
    DivisionByZeroDomainError,
    InvalidMathDomainError,
    MissingParameterError,
)
from app.scientific_reasoning.schemas.uncertainty import UncertaintyResult


class UncertaintyEngine:
    """First-order derivative uncertainty propagation assuming independent variables."""

    def propagate(
        self,
        expression: str,
        values: Mapping[str, float],
        uncertainties: Mapping[str, float] | None = None,
    ) -> UncertaintyResult:
        lhs_expr, rhs_expr = parse_equation_or_expr(expression)
        target_expr = rhs_expr if rhs_expr is not None else lhs_expr
        symbols = sorted(str(sym) for sym in target_expr.free_symbols)
        missing_params = [sym for sym in symbols if sym not in values]
        if missing_params:
            raise MissingParameterError(
                f"Missing nominal values for uncertainty propagation: {', '.join(missing_params)}"
            )

        subs_map = {sp.Symbol(k): float(v) for k, v in values.items()}
        nominal_eval = target_expr.evalf(subs=subs_map)
        if nominal_eval.has(sp.zoo, sp.nan) or nominal_eval in (sp.oo, -sp.oo):
            raise DivisionByZeroDomainError("Expression evaluation produced undefined or infinite value.")
        if getattr(nominal_eval, "is_real", None) is False or nominal_eval.has(sp.I):
            raise InvalidMathDomainError("Expression evaluation produced a non-real value.")

        nominal_value = float(nominal_eval)
        if not math.isfinite(nominal_value):
            raise InvalidMathDomainError("Expression evaluation produced a non-finite value.")

        unc_map = dict(uncertainties or {})
        missing_unc = [sym for sym in symbols if sym not in unc_map or unc_map[sym] is None]
        provided_unc = [sym for sym in symbols if sym in unc_map and unc_map[sym] is not None]

        assumptions = [
            "First-order Taylor series approximation linearized around nominal values.",
            "Input variables assumed statistically independent (zero covariance).",
        ]

        if not provided_unc:
            return UncertaintyResult(
                value=nominal_value,
                standard_uncertainty=None,
                relative_uncertainty_percent=None,
                method="first_order_taylor",
                assumptions=assumptions,
                missing_uncertainties=missing_unc,
                explanation=(
                    "Nominal value computed, but no input uncertainties were provided; "
                    "output uncertainty cannot be quantified without input uncertainty estimates."
                ),
            )

        for sym in provided_unc:
            if float(unc_map[sym]) < 0:
                raise InvalidMathDomainError(f"Uncertainty for '{sym}' cannot be negative.")

        variance = 0.0
        for sym_name in provided_unc:
            sym = sp.Symbol(sym_name)
            partial = sp.diff(target_expr, sym).evalf(subs=subs_map)
            if partial.has(sp.zoo, sp.nan) or partial in (sp.oo, -sp.oo):
                raise DivisionByZeroDomainError(
                    f"Partial derivative with respect to '{sym_name}' is undefined at nominal point."
                )
            if partial.has(sp.I):
                raise InvalidMathDomainError(
                    f"Partial derivative with respect to '{sym_name}' is non-real at nominal point."
                )
            partial_val = float(partial)
            variance += (partial_val * float(unc_map[sym_name])) ** 2

        std_unc = math.sqrt(variance)
        rel_unc = (std_unc / abs(nominal_value) * 100.0) if nominal_value != 0.0 else None

        explanation = (
            f"Propagated uncertainty across {len(provided_unc)} parameter(s) using first-order Taylor series."
        )
        if missing_unc:
            explanation += (
                f" Note: uncertainties were not provided for {', '.join(missing_unc)} "
                "and were omitted from the variance sum."
            )

        return UncertaintyResult(
            value=nominal_value,
            standard_uncertainty=std_unc,
            relative_uncertainty_percent=rel_unc,
            method="first_order_taylor",
            assumptions=assumptions,
            missing_uncertainties=missing_unc,
            explanation=explanation,
        )
