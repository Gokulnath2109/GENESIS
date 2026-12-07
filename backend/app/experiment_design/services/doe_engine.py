from __future__ import annotations

import itertools
from typing import Any

from app.experiment_design.config import get_experiment_design_config
from app.experiment_design.exceptions import (
    FactorialDesignTooLargeError,
    InvalidFactorLevelsError,
)
from app.experiment_design.schemas.factors import DOEDesignMatrix, FactorDefinition


class DOEEngine:
    """Deterministic Design-of-Experiments (DOE) matrix builder with combinatorial bounds."""

    def build_matrix(
        self,
        factors: list[FactorDefinition],
        method: str = "full_factorial",
        allow_fractional: bool = False,
    ) -> DOEDesignMatrix:
        if not factors:
            return DOEDesignMatrix(
                doe_method="not_applicable",
                factors=[],
                combinations=[],
                total_runs=0,
                interaction_coverage="No experimental factors supplied.",
                limitations=["No factors defined for DOE matrix generation."],
            )

        cfg = get_experiment_design_config()
        if len(factors) > cfg.max_factors:
            raise FactorialDesignTooLargeError(
                f"Factor count ({len(factors)}) exceeds configured maximum ({cfg.max_factors})."
            )

        for factor in factors:
            if len(factor.levels) < 1:
                raise InvalidFactorLevelsError(f"Factor '{factor.name}' must have at least 1 level.")
            if len(set(map(str, factor.levels))) != len(factor.levels):
                raise InvalidFactorLevelsError(f"Factor '{factor.name}' contains duplicate levels.")

        if method == "one_factor_at_a_time":
            return self._build_ofat(factors)

        if method == "fractional_factorial":
            return self._build_fractional(factors, allow_fractional=allow_fractional)

        if method == "response_surface":
            return self._build_response_surface(factors, max_combinations=cfg.max_combinations)

        # Full factorial / two_level_factorial / randomized_block
        total = 1
        for f in factors:
            total *= len(f.levels)
        if total > cfg.max_combinations:
            raise FactorialDesignTooLargeError(
                f"Full factorial requires {total} combinations, exceeding limit of {cfg.max_combinations}. "
                "Consider reducing factor levels or requesting a fractional factorial design."
            )

        keys = [f.symbol or f.name for f in factors]
        combos: list[dict[str, Any]] = []
        for idx, prod in enumerate(itertools.product(*(f.levels for f in factors)), start=1):
            row: dict[str, Any] = {"run_order": idx}
            row.update(dict(zip(keys, prod, strict=True)))
            combos.append(row)

        effective_method = "two_level_factorial" if all(len(f.levels) == 2 for f in factors) and method == "two_level_factorial" else method
        return DOEDesignMatrix(
            doe_method=effective_method,  # type: ignore[arg-type]
            factors=factors,
            combinations=combos,
            total_runs=len(combos),
            is_fractional=False,
            interaction_coverage="Supports estimation of all main effects and all multi-factor interactions.",
            limitations=[],
        )

    def _build_ofat(self, factors: list[FactorDefinition]) -> DOEDesignMatrix:
        baseline = {f.symbol or f.name: f.levels[0] for f in factors}
        combos: list[dict[str, Any]] = [{"run_order": 1, **baseline}]
        run_idx = 2
        for f in factors:
            key = f.symbol or f.name
            for level in f.levels[1:]:
                row = dict(baseline)
                row[key] = level
                combos.append({"run_order": run_idx, **row})
                run_idx += 1

        return DOEDesignMatrix(
            doe_method="one_factor_at_a_time",
            factors=factors,
            combinations=combos,
            total_runs=len(combos),
            is_fractional=True,
            alias_disclosure="OFAT varies one factor at a time around a baseline; interaction effects are confounded.",
            interaction_coverage="Main effects only; cannot estimate factor interactions.",
            limitations=[
                "One-factor-at-a-time (OFAT) cannot detect or estimate interaction effects between factors."
            ],
        )

    def _build_fractional(
        self, factors: list[FactorDefinition], allow_fractional: bool
    ) -> DOEDesignMatrix:
        if not allow_fractional:
            raise InvalidFactorLevelsError(
                "Fractional factorial design requested without allow_fractional=True disclosure flag."
            )
        if len(factors) < 3 or any(len(f.levels) != 2 for f in factors):
            raise InvalidFactorLevelsError(
                "Half-fraction 2^(k-1) design requires at least 3 factors, each with exactly 2 levels."
            )
        cfg = get_experiment_design_config()
        half_runs = 2 ** (len(factors) - 1)
        if half_runs > cfg.max_combinations:
            raise FactorialDesignTooLargeError(
                f"Half-fraction requires {half_runs} runs, exceeding limit of {cfg.max_combinations}."
            )

        keys = [f.symbol or f.name for f in factors]
        # Principal half-fraction: product of coded signs (-1, +1) equals +1
        combos: list[dict[str, Any]] = []
        run_idx = 1
        for coded in itertools.product([-1, 1], repeat=len(factors) - 1):
            last_coded = 1
            for c in coded:
                last_coded *= c
            full_coded = (*coded, last_coded)
            row: dict[str, Any] = {"run_order": run_idx}
            for k, f, sign in zip(keys, factors, full_coded, strict=True):
                row[k] = f.levels[0] if sign == -1 else f.levels[1]
            combos.append(row)
            run_idx += 1

        resolution = f"Resolution {len(factors)}"
        alias_msg = (
            f"Principal 2^({len(factors)}-1) half-fraction ({resolution}); "
            f"defining contrast I = {'*'.join(keys)}. "
            "Main effects are aliased with (k-1)-factor interactions."
        )
        return DOEDesignMatrix(
            doe_method="fractional_factorial",
            factors=factors,
            combinations=combos,
            total_runs=len(combos),
            is_fractional=True,
            alias_disclosure=alias_msg,
            interaction_coverage=f"{resolution}: main effects estimable only if higher-order interactions are negligible.",
            limitations=[
                alias_msg,
                "Higher-order interaction effects are aliased and cannot be independently separated.",
            ],
        )

    def _build_response_surface(
        self, factors: list[FactorDefinition], max_combinations: int
    ) -> DOEDesignMatrix:
        numeric_factors = [
            f for f in factors if all(isinstance(lv, (int, float)) for lv in f.levels) and len(f.levels) >= 2
        ]
        if not numeric_factors:
            raise InvalidFactorLevelsError(
                "Response surface design requires numeric factors with at least 2 levels."
            )
        two_level_count = 2 ** len(numeric_factors)
        axial_count = 2 * len(numeric_factors)
        center_count = 1
        total_est = two_level_count + axial_count + center_count
        if total_est > max_combinations:
            raise FactorialDesignTooLargeError(
                f"Response surface design requires {total_est} runs, exceeding limit of {max_combinations}."
            )

        keys = [f.symbol or f.name for f in numeric_factors]
        lows = [min(float(lv) for lv in f.levels) for f in numeric_factors]
        highs = [max(float(lv) for lv in f.levels) for f in numeric_factors]
        mids = [(lo + hi) / 2.0 for lo, hi in zip(lows, highs, strict=True)]

        combos: list[dict[str, Any]] = []
        run_idx = 1
        # Factorial corners
        for corner in itertools.product(*zip(lows, highs, strict=True)):
            combos.append({"run_order": run_idx, "point_type": "factorial", **dict(zip(keys, corner, strict=True))})
            run_idx += 1
        # Face-centered axial points
        for idx, k in enumerate(keys):
            for bound in (lows[idx], highs[idx]):
                pt = dict(zip(keys, mids, strict=True))
                pt[k] = bound
                combos.append({"run_order": run_idx, "point_type": "axial", **pt})
                run_idx += 1
        # Center point
        combos.append({"run_order": run_idx, "point_type": "center", **dict(zip(keys, mids, strict=True))})

        return DOEDesignMatrix(
            doe_method="response_surface",
            factors=numeric_factors,
            combinations=combos,
            total_runs=len(combos),
            is_fractional=False,
            interaction_coverage="Supports quadratic response surface and two-factor interaction estimation.",
            limitations=[
                "Face-centered central composite design with 1 center point; pure error replication requires additional center runs."
            ],
        )
