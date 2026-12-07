from __future__ import annotations

import math
from collections.abc import Mapping

from app.scientific_reasoning.schemas.analysis import ConstraintCheckResult
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.units import UnitCheckResult
from app.scientific_reasoning.schemas.variable import ScientificVariable


class ConstraintEngine:
    """Evaluates mathematical validity, unit consistency, physical bounds, and domain assumptions."""

    _NON_NEGATIVE_UNITS = {"K", "kg", "g", "mol", "m", "cm", "mm", "nm", "s", "ms", "Pa", "kPa", "MPa"}

    def evaluate_constraints(
        self,
        variables: list[ScientificVariable],
        equations: list[ScientificEquation],
        dimensional_checks: list[UnitCheckResult],
        evaluated_outputs: Mapping[str, float] | None = None,
    ) -> list[ConstraintCheckResult]:
        checks: list[ConstraintCheckResult] = []
        outputs = dict(evaluated_outputs or {})

        # 1. Mathematical validity
        if outputs:
            non_finite = [k for k, v in outputs.items() if not math.isfinite(v)]
            if non_finite:
                checks.append(
                    ConstraintCheckResult(
                        constraint_name="finite_real_outputs",
                        category="mathematical_validity",
                        status="FAIL",
                        explanation=f"Non-finite output detected for: {', '.join(non_finite)}.",
                    )
                )
            else:
                checks.append(
                    ConstraintCheckResult(
                        constraint_name="finite_real_outputs",
                        category="mathematical_validity",
                        status="PASS",
                        explanation="All evaluated mathematical outputs are finite real numbers.",
                    )
                )
        elif equations:
            checks.append(
                ConstraintCheckResult(
                    constraint_name="finite_real_outputs",
                    category="mathematical_validity",
                    status="UNKNOWN",
                    explanation="Equations were not numerically evaluated due to missing parameter values.",
                )
            )

        # 2. Unit consistency
        if not dimensional_checks:
            checks.append(
                ConstraintCheckResult(
                    constraint_name="dimensional_consistency",
                    category="unit_consistency",
                    status="UNKNOWN",
                    explanation="No dimensional analysis checks were performed.",
                )
            )
        else:
            failed_units = [c for c in dimensional_checks if c.status == "INCONSISTENT"]
            unknown_units = [c for c in dimensional_checks if c.status == "UNKNOWN"]
            if failed_units:
                checks.append(
                    ConstraintCheckResult(
                        constraint_name="dimensional_consistency",
                        category="unit_consistency",
                        status="FAIL",
                        explanation="; ".join(c.explanation for c in failed_units),
                    )
                )
            elif unknown_units:
                checks.append(
                    ConstraintCheckResult(
                        constraint_name="dimensional_consistency",
                        category="unit_consistency",
                        status="UNKNOWN",
                        explanation="; ".join(c.explanation for c in unknown_units),
                    )
                )
            else:
                checks.append(
                    ConstraintCheckResult(
                        constraint_name="dimensional_consistency",
                        category="unit_consistency",
                        status="PASS",
                        explanation="All checked equations are dimensionally consistent.",
                    )
                )

        # 3. Physical constraints & variable domain bounds
        for var in variables:
            val = var.value
            if val is None:
                continue
            if var.value_range is not None:
                low, high = var.value_range
                if val < low or val > high:
                    checks.append(
                        ConstraintCheckResult(
                            constraint_name=f"domain_range_{var.symbol}",
                            category="physical_constraint",
                            status="FAIL",
                            explanation=f"Variable '{var.symbol}'={val} violates value_range [{low}, {high}].",
                        )
                    )
                else:
                    checks.append(
                        ConstraintCheckResult(
                            constraint_name=f"domain_range_{var.symbol}",
                            category="physical_constraint",
                            status="PASS",
                            explanation=f"Variable '{var.symbol}'={val} satisfies value_range [{low}, {high}].",
                        )
                    )
            if var.unit in self._NON_NEGATIVE_UNITS and val < 0:
                checks.append(
                    ConstraintCheckResult(
                        constraint_name=f"physical_non_negative_{var.symbol}",
                        category="physical_constraint",
                        status="FAIL",
                        explanation=f"Physical quantity '{var.symbol}' in '{var.unit}' cannot be negative ({val}).",
                    )
                )

        # 4. Domain assumptions
        declared_conditions = [cond for eq in equations for cond in eq.applicability_conditions]
        if declared_conditions:
            checks.append(
                ConstraintCheckResult(
                    constraint_name="equation_applicability_conditions",
                    category="domain_assumption",
                    status="UNKNOWN",
                    explanation=(
                        "Model applicability relies on declared domain conditions that require experimental "
                        f"or contextual verification: {'; '.join(declared_conditions)}"
                    ),
                )
            )

        return checks
