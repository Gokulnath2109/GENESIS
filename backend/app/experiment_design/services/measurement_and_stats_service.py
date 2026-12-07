from __future__ import annotations

import uuid

from app.experiment_design.schemas.experiment import StudyCategory
from app.experiment_design.schemas.measurements import MeasurementSpec
from app.experiment_design.schemas.sample_size import SampleSizePlan
from app.experiment_design.schemas.statistical_plan import StatisticalAnalysisPlan
from app.experiment_design.schemas.variables import (
    ExperimentalVariable,
    ExperimentalVariableRole,
)


class MeasurementPlanService:
    """Constructs structured measurement specifications without inventing precision or instrument specs."""

    def build_plan(self, variables: list[ExperimentalVariable]) -> list[MeasurementSpec]:
        outcomes = [
            v
            for v in variables
            if v.role in (ExperimentalVariableRole.DEPENDENT, ExperimentalVariableRole.CONTROL)
        ]
        if not outcomes:
            outcomes = variables[:2]

        specs: list[MeasurementSpec] = []
        for var in outcomes:
            missing: list[str] = []
            if not var.unit:
                missing.append("unit")
            if not var.measurement_method:
                missing.append("measurement_method")
            missing.append("instrument_precision")
            missing.append("calibration_protocol")

            specs.append(
                MeasurementSpec(
                    measurement_id=f"meas_{uuid.uuid4().hex[:8]}",
                    outcome_variable=var.name,
                    description=var.description or f"Planned measurement of {var.name}",
                    unit=var.unit,
                    method=var.measurement_method,
                    instrument_category=None,
                    sampling_schedule=None,
                    precision=None,
                    data_type=var.data_type,
                    quality_controls=[
                        "Verify instrument calibration prior to run.",
                        "Record raw timestamps, environmental metadata, and any protocol deviations.",
                    ],
                    missing_fields=missing,
                    provenance=var.provenance,
                )
            )
        return specs


class StatisticalPlanService:
    """Selects Module 08-compatible statistical analysis plans without fabricating thresholds or results."""

    def build_plan(
        self,
        category: StudyCategory,
        variables: list[ExperimentalVariable],
        hypothesis_statement: str,
        sample_size_plan: SampleSizePlan | None,
        significance_threshold: float | None = None,
    ) -> StatisticalAnalysisPlan:
        dvs = [v.name for v in variables if v.role == ExperimentalVariableRole.DEPENDENT]
        ivs = [v.name for v in variables if v.role == ExperimentalVariableRole.INDEPENDENT]
        covariates = [
            v.name
            for v in variables
            if v.role in (ExperimentalVariableRole.CONTROL, ExperimentalVariableRole.CONFOUNDING)
        ]

        primary_endpoint = dvs[0] if dvs else "Primary outcome (unspecified)"
        secondary_endpoints = dvs[1:] if len(dvs) > 1 else []

        if category == StudyCategory.OBSERVATIONAL_STUDY:
            proposed_test = "Pearson/Spearman correlation or OLS linear regression with covariate disclosure"
            module08_method = "pearson"
            comparison_strategy = "Associational analysis across observed exposure levels; no causal attribution."
            assumptions = [
                "Independence of observations.",
                "Linearity/monotonicity and absence of unmeasured confounding.",
            ]
        elif category == StudyCategory.LONGITUDINAL_STUDY:
            proposed_test = "Paired / repeated-measures comparison across timepoints"
            module08_method = "ttest_paired"
            comparison_strategy = "Within-unit baseline vs follow-up contrasts."
            assumptions = [
                "Paired differences approximately normal or sufficient sample size.",
                "Missingness/attrition mechanism documented.",
            ]
        elif category == StudyCategory.FACTORIAL_DESIGN:
            proposed_test = "Linear regression / factorial main-and-interaction model"
            module08_method = "linear_regression"
            comparison_strategy = "Estimate main effects and estimable factor interactions."
            assumptions = [
                "Independent errors with constant variance across factor combinations.",
                "Model hierarchy and aliasing constraints respected.",
            ]
        elif category == StudyCategory.COMPUTATIONAL_EXPERIMENT:
            proposed_test = "Descriptive summary, sensitivity elasticity, and error/residual regression"
            module08_method = "descriptive"
            comparison_strategy = "Deterministic parameter sweep comparison against validation reference."
            assumptions = [
                "Numerical solver convergence verified at each design point.",
            ]
        else:
            proposed_test = "Independent two-sample t-test (Welch) / linear regression contrast"
            module08_method = "ttest_ind"
            comparison_strategy = (
                f"Compare treatment conditions ({', '.join(ivs) or 'factor'}) against control/baseline."
            )
            assumptions = [
                "Random assignment and independence of experimental units.",
                "Approximate normality or adequate group sample sizes.",
            ]

        warnings: list[str] = []
        if significance_threshold is None:
            warnings.append(
                "No statistical significance threshold (alpha) was explicitly specified; "
                "researcher must pre-register alpha prior to data collection."
            )
        if sample_size_plan is not None and sample_size_plan.missing_parameters:
            warnings.append(
                "Sample size remains unestimated due to missing inputs: "
                f"{', '.join(sample_size_plan.missing_parameters)}."
            )
        if category == StudyCategory.OBSERVATIONAL_STUDY:
            warnings.append("Observational association does not establish causation.")

        return StatisticalAnalysisPlan(
            primary_endpoint=primary_endpoint,
            secondary_endpoints=secondary_endpoints,
            hypothesis_tested=hypothesis_statement,
            outcome_type="continuous",
            proposed_test=proposed_test,
            module08_method=module08_method,
            secondary_analyses=["descriptive", "spearman"],
            comparison_strategy=comparison_strategy,
            covariates=covariates,
            assumptions=assumptions,
            missing_data_strategy="Document missing observations explicitly; perform sensitivity check for missingness.",
            multiple_comparison_policy="Apply Holm-Bonferroni or FDR adjustment when testing multiple endpoints.",
            effect_size_definition="Report standardized effect size (e.g., Cohen's d, r, or R^2) alongside p-values.",
            confidence_interval_strategy="Report 95% confidence intervals for primary effect estimates.",
            significance_threshold=significance_threshold,
            warnings=warnings,
        )
