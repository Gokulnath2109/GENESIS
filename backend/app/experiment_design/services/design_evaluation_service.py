from __future__ import annotations

from app.experiment_design.schemas.experiment import (
    DesignScoreBreakdown,
    ExperimentDesignRecord,
    FeasibilityStatus,
    StudyCategory,
)
from app.experiment_design.schemas.response import (
    CompareDesignsResponse,
    DesignComparisonEntry,
)
from app.experiment_design.schemas.safety import SafetyReviewStatus
from app.experiment_design.schemas.sample_size import SampleSizeStatus


class DesignEvaluationService:
    """Explainable multi-criteria design evaluator that never inflates scores for missing info."""

    def evaluate(self, record: ExperimentDesignRecord) -> DesignScoreBreakdown:
        unavailable: list[str] = []

        hyp_align = 85.0 if record.hypothesis_id else 60.0
        suitability = 85.0 if record.variables else 40.0
        internal_val = (
            85.0
            if (record.control_groups and record.randomization_plan.seed is not None)
            else (65.0 if record.category == StudyCategory.OBSERVATIONAL_STUDY else 50.0)
        )

        # Measurement quality penalizes missing fields instead of assuming 100
        if not record.measurements:
            meas_qual = 20.0
            unavailable.append("measurement_specifications")
        else:
            avg_missing = sum(len(m.missing_fields) for m in record.measurements) / len(record.measurements)
            meas_qual = max(35.0, 90.0 - avg_missing * 12.0)

        stat_app = 85.0 if record.statistical_plan is not None else 30.0
        if record.statistical_plan and record.statistical_plan.significance_threshold is None:
            stat_app -= 10.0

        if record.sample_size_plan is None or record.sample_size_plan.status != SampleSizeStatus.ESTIMATED:
            rep_adeq = 40.0
            unavailable.append("prospective_sample_size")
        else:
            rep_adeq = 85.0

        confounder_mgmt = 80.0 if record.confounders_and_biases else 55.0
        repro = 85.0 if (record.randomization_plan.seed is not None or record.category == StudyCategory.COMPUTATIONAL_EXPERIMENT) else 65.0

        feas_map = {
            FeasibilityStatus.FEASIBLE: 90.0,
            FeasibilityStatus.CONDITIONALLY_FEASIBLE: 65.0,
            FeasibilityStatus.NEEDS_MORE_INFORMATION: 45.0,
            FeasibilityStatus.INSUFFICIENT_RESOURCES: 25.0,
            FeasibilityStatus.NEEDS_EXPERT_REVIEW: 40.0,
            FeasibilityStatus.NOT_FEASIBLE: 10.0,
        }
        feas_score = feas_map.get(record.feasibility.status, 50.0)

        if record.safety_review.safety_status in (
            SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER,
            SafetyReviewStatus.NOT_APPLICABLE,
        ):
            safety_score = 95.0
        elif record.safety_review.safety_status == SafetyReviewStatus.REJECTED:
            safety_score = 0.0
        else:
            safety_score = 50.0

        overall = (
            0.15 * hyp_align
            + 0.12 * suitability
            + 0.12 * internal_val
            + 0.10 * meas_qual
            + 0.12 * stat_app
            + 0.10 * rep_adeq
            + 0.08 * confounder_mgmt
            + 0.08 * repro
            + 0.08 * feas_score
            + 0.05 * safety_score
        )

        return DesignScoreBreakdown(
            hypothesis_alignment=round(hyp_align, 2),
            scientific_suitability=round(suitability, 2),
            internal_validity=round(internal_val, 2),
            measurement_quality=round(meas_qual, 2),
            statistical_appropriateness=round(stat_app, 2),
            replication_adequacy=round(rep_adeq, 2),
            confounder_management=round(confounder_mgmt, 2),
            reproducibility=round(repro, 2),
            feasibility_score=round(feas_score, 2),
            safety_readiness=round(safety_score, 2),
            overall_design_score=round(overall, 2),
            formula_explanation=(
                "Weighted sum across 10 methodological dimensions; missing sample-size or "
                "measurement metadata lowers scores and is never inflated."
            ),
            unavailable_dimensions=unavailable,
        )


class DesignComparisonService:
    """Compares candidate experiment designs using explainable criteria."""

    def compare(self, designs: list[ExperimentDesignRecord]) -> CompareDesignsResponse:
        entries = [
            DesignComparisonEntry(
                design_id=d.design_id,
                title=d.title,
                category=d.category.value,
                overall_design_score=d.evaluation.overall_design_score,
                feasibility_status=d.feasibility.status.value,
                safety_status=d.safety_review.safety_status.value,
                estimated_total_sample_size=(
                    d.sample_size_plan.estimated_total if d.sample_size_plan else None
                ),
                warnings_count=len(d.warnings),
            )
            for d in designs
        ]
        entries.sort(key=lambda e: e.overall_design_score, reverse=True)
        best_id = entries[0].design_id if entries else None
        notes = [
            "Design quality score does not guarantee experimental success or substitute for human safety approval."
        ]
        return CompareDesignsResponse(
            designs=entries,
            recommended_design_id=best_id,
            comparison_notes=notes,
        )
