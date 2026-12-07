import math
import statistics

import mpmath

from app.scientific_reasoning.config import get_reasoning_config
from app.scientific_reasoning.exceptions import (
    InsufficientDatasetError,
    StatisticalAssumptionError,
)
from app.scientific_reasoning.schemas.analysis import StatisticalAnalysisResult


def _validate_series(values: list[float], name: str = "x") -> list[float]:
    cfg = get_reasoning_config()
    if len(values) > cfg.max_dataset_size:
        raise StatisticalAssumptionError(
            f"Dataset '{name}' exceeds maximum size of {cfg.max_dataset_size}."
        )
    if any(not math.isfinite(v) for v in values):
        raise StatisticalAssumptionError(f"Dataset '{name}' contains NaN or infinite values.")
    return values


def _two_tailed_t_p_value(t_stat: float, df: float) -> float:
    """Computes exact two-tailed p-value for Student's t using regularized incomplete beta."""
    if df <= 0:
        return 1.0
    x = df / (df + t_stat * t_stat)
    p = float(mpmath.betainc(df / 2.0, 0.5, 0.0, x, regularized=True))
    return max(0.0, min(1.0, p))


def _ranks(values: list[float]) -> list[float]:
    indexed = sorted(enumerate(values), key=lambda pair: pair[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


class StatisticalEngine:
    """Deterministic statistical analysis engine with explicit assumption disclosures."""

    def analyze(
        self,
        *,
        method: str,
        x: list[float],
        y: list[float] | None = None,
        alpha: float = 0.05,
    ) -> StatisticalAnalysisResult:
        x_clean = _validate_series(x, "x")
        n = len(x_clean)
        limitations = [
            "Statistical significance does not establish scientific importance or causality.",
            "No multiple-comparison correction applied.",
        ]
        if n < 10:
            limitations.append(f"Small sample size (n={n}); statistical power may be limited.")

        if method == "descriptive":
            sorted_x = sorted(x_clean)
            std = statistics.stdev(x_clean) if n > 1 else 0.0
            var = statistics.variance(x_clean) if n > 1 else 0.0
            return StatisticalAnalysisResult(
                method="descriptive",
                sample_size=n,
                summary_stats={
                    "mean": statistics.mean(x_clean),
                    "median": statistics.median(x_clean),
                    "variance": var,
                    "std_dev": std,
                    "min": sorted_x[0],
                    "max": sorted_x[-1],
                },
                assumption_checks=["Checked all observations are finite real numbers."],
                limitations=limitations,
            )

        if y is None:
            raise InsufficientDatasetError(f"Method '{method}' requires both 'x' and 'y' series.")
        y_clean = _validate_series(y, "y")

        if method in ("pearson", "spearman", "linear_regression", "ttest_paired"):
            if len(x_clean) != len(y_clean):
                raise StatisticalAssumptionError(
                    f"Paired/relational method '{method}' requires equal lengths (got {len(x_clean)} vs {len(y_clean)})."
                )
            if n < 3 and method in ("pearson", "spearman", "linear_regression"):
                raise InsufficientDatasetError("At least 3 paired observations are required.")

        if method in ("pearson", "spearman"):
            xs = _ranks(x_clean) if method == "spearman" else x_clean
            ys = _ranks(y_clean) if method == "spearman" else y_clean
            mx, my = statistics.mean(xs), statistics.mean(ys)
            num = sum((a - mx) * (b - my) for a, b in zip(xs, ys, strict=True))
            den_x = math.sqrt(sum((a - mx) ** 2 for a in xs))
            den_y = math.sqrt(sum((b - my) ** 2 for b in ys))
            if den_x == 0 or den_y == 0:
                raise StatisticalAssumptionError("Zero variance in input series; correlation undefined.")
            r = max(-1.0, min(1.0, num / (den_x * den_y)))
            df = float(n - 2)
            t_stat = r * math.sqrt(df / max(1e-15, 1.0 - r * r))
            p_val = _two_tailed_t_p_value(t_stat, df)
            return StatisticalAnalysisResult(
                method=method,
                sample_size=n,
                summary_stats={"r": round(r, 6), "r_squared": round(r * r, 6)},
                test_statistic=round(t_stat, 6),
                degrees_of_freedom=df,
                p_value=round(p_val, 8),
                effect_size=round(r, 6),
                assumption_checks=[
                    "Verified non-zero variance and equal paired sample lengths.",
                    "Pearson assumes linear relationship; Spearman uses rank-order monotonicity.",
                ],
                limitations=[*limitations, "Correlation does not imply causation."],
            )

        if method == "linear_regression":
            mx, my = statistics.mean(x_clean), statistics.mean(y_clean)
            sxx = sum((a - mx) ** 2 for a in x_clean)
            if sxx == 0:
                raise StatisticalAssumptionError("Zero variance in predictor x; OLS slope undefined.")
            sxy = sum((a - mx) * (b - my) for a, b in zip(x_clean, y_clean, strict=True))
            slope = sxy / sxx
            intercept = my - slope * mx
            residuals = [b - (slope * a + intercept) for a, b in zip(x_clean, y_clean, strict=True)]
            ss_res = sum(r * r for r in residuals)
            ss_tot = sum((b - my) ** 2 for b in y_clean)
            r_sq = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
            return StatisticalAnalysisResult(
                method="linear_regression",
                sample_size=n,
                summary_stats={
                    "slope": round(slope, 6),
                    "intercept": round(intercept, 6),
                    "r_squared": round(r_sq, 6),
                    "residual_sum_squares": round(ss_res, 6),
                },
                assumption_checks=["Checked predictor variance > 0; OLS assumes homoscedastic residuals."],
                limitations=limitations,
            )

        if method == "ttest_ind":
            if len(x_clean) < 2 or len(y_clean) < 2:
                raise InsufficientDatasetError("Independent t-test requires >= 2 observations per group.")
            mx, my = statistics.mean(x_clean), statistics.mean(y_clean)
            vx, vy = statistics.variance(x_clean), statistics.variance(y_clean)
            nx, ny = len(x_clean), len(y_clean)
            se_sq = vx / nx + vy / ny
            if se_sq == 0:
                raise StatisticalAssumptionError("Both groups have zero variance.")
            t_stat = (mx - my) / math.sqrt(se_sq)
            df = (se_sq ** 2) / (((vx / nx) ** 2) / (nx - 1) + ((vy / ny) ** 2) / (ny - 1))
            p_val = _two_tailed_t_p_value(t_stat, df)
            return StatisticalAnalysisResult(
                method="welch_ttest_ind",
                sample_size=nx + ny,
                summary_stats={"mean_x": mx, "mean_y": my, "mean_diff": mx - my},
                test_statistic=round(t_stat, 6),
                degrees_of_freedom=round(df, 4),
                p_value=round(p_val, 8),
                assumption_checks=["Welch's unequal-variance t-test applied; assumes approximate normality."],
                limitations=limitations,
            )

        # ttest_paired
        if n < 2:
            raise InsufficientDatasetError("Paired t-test requires >= 2 paired observations.")
        diffs = [a - b for a, b in zip(x_clean, y_clean, strict=True)]
        md = statistics.mean(diffs)
        vd = statistics.variance(diffs)
        if vd == 0:
            raise StatisticalAssumptionError("Zero variance in paired differences.")
        t_stat = md / math.sqrt(vd / n)
        df = float(n - 1)
        p_val = _two_tailed_t_p_value(t_stat, df)
        return StatisticalAnalysisResult(
            method="ttest_paired",
            sample_size=n,
            summary_stats={"mean_difference": md, "std_difference": math.sqrt(vd)},
            test_statistic=round(t_stat, 6),
            degrees_of_freedom=df,
            p_value=round(p_val, 8),
            assumption_checks=["Checked paired sample lengths match and difference variance > 0."],
            limitations=limitations,
        )
