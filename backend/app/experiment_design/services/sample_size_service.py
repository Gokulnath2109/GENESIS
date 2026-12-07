from __future__ import annotations

import math

import mpmath

from app.experiment_design.exceptions import InvalidStatisticalAssumptionError
from app.experiment_design.schemas.request import SampleSizeAssumptionsInput
from app.experiment_design.schemas.sample_size import (
    SampleSizePlan,
    SampleSizeSensitivityEntry,
    SampleSizeStatus,
)


def _normal_quantile(p: float) -> float:
    """Exact standard normal quantile z_p via mpmath.erfinv."""
    if not (0.0 < p < 1.0):
        raise InvalidStatisticalAssumptionError(f"Probability p={p} must lie strictly in (0, 1).")
    return float(math.sqrt(2.0) * mpmath.erfinv(2.0 * p - 1.0))


class SampleSizeService:
    """Prospective power & sample-size planner with explicit assumption disclosures."""

    _SUPPORTED_MODELS = {
        "two_sample_mean",
        "paired_mean",
        "two_sample_proportion",
        "correlation",
        "linear_regression",
    }

    def estimate(
        self,
        assumptions: SampleSizeAssumptionsInput | None,
        num_groups: int = 2,
    ) -> SampleSizePlan:
        if assumptions is None:
            return SampleSizePlan(
                status=SampleSizeStatus.INSUFFICIENT_INPUTS,
                method="not_computed",
                analysis_type="unspecified",
                missing_parameters=["desired_power", "alpha", "effect_size"],
                assumptions=[],
                disclosures=[
                    "No statistical power or effect-size assumptions were provided; "
                    "GENESIS will not fabricate sample sizes using arbitrary defaults."
                ],
            )

        analysis_type = assumptions.analysis_type
        if analysis_type not in self._SUPPORTED_MODELS:
            return SampleSizePlan(
                status=SampleSizeStatus.UNSUPPORTED_MODEL,
                method="unsupported",
                analysis_type=analysis_type,
                desired_power=assumptions.desired_power,
                alpha=assumptions.alpha,
                effect_size=assumptions.effect_size,
                missing_parameters=[],
                disclosures=[
                    f"Sample-size calculation for '{analysis_type}' is not supported; "
                    f"supported models: {', '.join(sorted(self._SUPPORTED_MODELS))}."
                ],
            )

        missing: list[str] = []
        if assumptions.desired_power is None:
            missing.append("desired_power")
        if assumptions.alpha is None:
            missing.append("alpha")
        if assumptions.effect_size is None:
            missing.append("effect_size")

        if missing:
            return SampleSizePlan(
                status=SampleSizeStatus.INSUFFICIENT_INPUTS,
                method=f"prospective_{analysis_type}",
                analysis_type=analysis_type,
                desired_power=assumptions.desired_power,
                alpha=assumptions.alpha,
                effect_size=assumptions.effect_size,
                variance=assumptions.variance,
                allocation_ratio=assumptions.allocation_ratio,
                attrition_rate=assumptions.attrition_rate,
                missing_parameters=missing,
                disclosures=[
                    f"Cannot compute prospective sample size; missing required inputs: {', '.join(missing)}."
                ],
            )

        power = float(assumptions.desired_power)  # type: ignore[arg-type]
        alpha = float(assumptions.alpha)  # type: ignore[arg-type]
        effect = float(assumptions.effect_size)  # type: ignore[arg-type]
        ratio = float(assumptions.allocation_ratio)
        attrition = float(assumptions.attrition_rate)

        z_alpha = _normal_quantile(1.0 - alpha / 2.0)
        z_beta = _normal_quantile(power)

        per_group, total = self._compute_n(
            analysis_type=analysis_type,
            z_alpha=z_alpha,
            z_beta=z_beta,
            effect=effect,
            variance=assumptions.variance,
            ratio=ratio,
            num_groups=num_groups,
        )

        adjusted = (
            math.ceil(total / (1.0 - attrition)) if attrition > 0.0 else total
        )

        # Sensitivity table across 0.8x, 1.0x, 1.2x of assumed effect size
        sensitivity_table: list[SampleSizeSensitivityEntry] = []
        for mult in (0.8, 1.0, 1.2):
            eff_i = effect * mult
            if analysis_type == "correlation" and eff_i >= 0.99:
                continue
            pg_i, tot_i = self._compute_n(
                analysis_type=analysis_type,
                z_alpha=z_alpha,
                z_beta=z_beta,
                effect=eff_i,
                variance=assumptions.variance,
                ratio=ratio,
                num_groups=num_groups,
            )
            sensitivity_table.append(
                SampleSizeSensitivityEntry(
                    effect_size=round(eff_i, 4),
                    estimated_per_group=pg_i,
                    estimated_total=tot_i,
                )
            )

        return SampleSizePlan(
            status=SampleSizeStatus.ESTIMATED,
            method=f"normal_approximation_{analysis_type}",
            analysis_type=analysis_type,
            desired_power=power,
            alpha=alpha,
            effect_size=effect,
            variance=assumptions.variance,
            allocation_ratio=ratio,
            attrition_rate=attrition,
            estimated_per_group=per_group,
            estimated_total=total,
            adjusted_for_attrition=adjusted,
            missing_parameters=[],
            assumptions=[
                f"Two-sided significance threshold alpha = {alpha}",
                f"Target statistical power (1 - beta) = {power}",
                f"Assumed effect size = {effect}",
                f"Group allocation ratio = {ratio}",
                f"Expected attrition rate = {attrition}",
            ],
            sensitivity_table=sensitivity_table,
            disclosures=[
                "Prospective sample-size estimate based strictly on stated planning assumptions; not actual observed data.",
                "Sample-size estimates do not guarantee scientifically sufficient evidence if effect-size or variance assumptions fail.",
            ],
        )

    @staticmethod
    def _compute_n(
        *,
        analysis_type: str,
        z_alpha: float,
        z_beta: float,
        effect: float,
        variance: float | None,
        ratio: float,
        num_groups: int,
    ) -> tuple[int, int]:
        if effect <= 0:
            raise InvalidStatisticalAssumptionError("effect_size must be strictly positive.")

        if analysis_type == "two_sample_mean":
            std_effect = effect / math.sqrt(variance) if variance is not None else effect
            n1 = math.ceil(((z_alpha + z_beta) ** 2 * (1.0 + 1.0 / ratio)) / (std_effect**2))
            n2 = math.ceil(n1 * ratio)
            return n1, n1 + n2

        if analysis_type == "paired_mean":
            std_effect = effect / math.sqrt(variance) if variance is not None else effect
            n = math.ceil(((z_alpha + z_beta) ** 2) / (std_effect**2)) + 2
            return n, n

        if analysis_type == "two_sample_proportion":
            # Cohen's h effect size
            n1 = math.ceil(((z_alpha + z_beta) ** 2 * (1.0 + 1.0 / ratio)) / (effect**2))
            n2 = math.ceil(n1 * ratio)
            return n1, n1 + n2

        if analysis_type == "correlation":
            if effect >= 1.0:
                raise InvalidStatisticalAssumptionError(
                    "For correlation sample-size estimation, effect_size (|r|) must be in (0, 1)."
                )
            z_r = math.atanh(effect)
            n = math.ceil(((z_alpha + z_beta) / z_r) ** 2) + 3
            return n, n

        # linear_regression (simple single-predictor approximation using f^2 or r)
        n = math.ceil(((z_alpha + z_beta) ** 2) / (effect**2)) + 2
        return n, max(n, n * max(1, num_groups - 1))
