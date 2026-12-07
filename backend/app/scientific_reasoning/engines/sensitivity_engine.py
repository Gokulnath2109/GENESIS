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
from app.scientific_reasoning.schemas.uncertainty import SensitivityEntry, SensitivityResult


class SensitivityEngine:
    """Local derivative and one-at-a-time perturbation sensitivity analysis."""

    def analyze(
        self,
        expression: str,
        nominal_values: Mapping[str, float],
        perturbation_fraction: float = 0.05,
        units: Mapping[str, str] | None = None,
    ) -> SensitivityResult:
        if perturbation_fraction <= 0 or perturbation_fraction >= 1:
            raise InvalidMathDomainError("perturbation_fraction must be strictly between 0 and 1.")

        lhs_expr, rhs_expr = parse_equation_or_expr(expression)
        target_expr = rhs_expr if rhs_expr is not None else lhs_expr
        symbols = sorted(str(sym) for sym in target_expr.free_symbols)
        missing = [sym for sym in symbols if sym not in nominal_values]
        if missing:
            raise MissingParameterError(
                f"Missing nominal values for sensitivity analysis: {', '.join(missing)}"
            )

        subs_map = {sp.Symbol(k): float(v) for k, v in nominal_values.items()}
        baseline_eval = target_expr.evalf(subs=subs_map)
        if baseline_eval.has(sp.zoo, sp.nan) or baseline_eval in (sp.oo, -sp.oo):
            raise DivisionByZeroDomainError("Baseline evaluation produced undefined or infinite value.")
        if baseline_eval.has(sp.I):
            raise InvalidMathDomainError("Baseline evaluation produced a non-real value.")
        baseline_output = float(baseline_eval)
        if not math.isfinite(baseline_output):
            raise InvalidMathDomainError("Baseline evaluation produced a non-finite value.")

        unit_map = dict(units or {})
        entries: list[SensitivityEntry] = []

        for sym_name in symbols:
            sym = sp.Symbol(sym_name)
            partial_expr = sp.diff(target_expr, sym)
            partial_eval = partial_expr.evalf(subs=subs_map)
            local_sens: float | None = None
            if not (partial_eval.has(sp.zoo, sp.nan, sp.I) or partial_eval in (sp.oo, -sp.oo)):
                val = float(partial_eval)
                if math.isfinite(val):
                    local_sens = val

            nominal_x = float(nominal_values[sym_name])
            elasticity: float | None = None
            if local_sens is not None and baseline_output != 0.0 and nominal_x != 0.0:
                elasticity = local_sens * (nominal_x / baseline_output)

            delta = abs(nominal_x) * perturbation_fraction if nominal_x != 0.0 else perturbation_fraction
            low_subs = dict(subs_map)
            low_subs[sym] = nominal_x - delta
            high_subs = dict(subs_map)
            high_subs[sym] = nominal_x + delta

            perturbed_low = self._safe_eval(target_expr, low_subs)
            perturbed_high = self._safe_eval(target_expr, high_subs)

            entries.append(
                SensitivityEntry(
                    symbol=sym_name,
                    partial_derivative=str(partial_expr),
                    local_sensitivity=local_sens,
                    normalized_elasticity=elasticity,
                    perturbed_low=perturbed_low,
                    perturbed_high=perturbed_high,
                    unit=unit_map.get(sym_name),
                )
            )

        dominant_parameter: str | None = None
        ranked_elasticity = [e for e in entries if e.normalized_elasticity is not None]
        if ranked_elasticity:
            dominant_parameter = max(
                ranked_elasticity,
                key=lambda item: abs(item.normalized_elasticity or 0.0),
            ).symbol
        else:
            ranked_local = [e for e in entries if e.local_sensitivity is not None]
            if ranked_local:
                dominant_parameter = max(
                    ranked_local,
                    key=lambda item: abs(item.local_sensitivity or 0.0),
                ).symbol

        return SensitivityResult(
            method="local_derivative_and_oat_perturbation",
            scope_note="Local sensitivity around nominal point; not a global sensitivity analysis.",
            baseline_output=baseline_output,
            entries=entries,
            dominant_parameter=dominant_parameter,
            limitations=[
                "Evaluated strictly at the provided nominal operating point.",
                "Does not capture interaction effects across simultaneous parameter variations.",
            ],
        )

    @staticmethod
    def _safe_eval(expr: sp.Expr, subs_map: dict[sp.Symbol, float]) -> float | None:
        try:
            res = expr.evalf(subs=subs_map)
            if res.has(sp.zoo, sp.nan, sp.I) or res in (sp.oo, -sp.oo):
                return None
            val = float(res)
            return val if math.isfinite(val) else None
        except Exception:
            return None
