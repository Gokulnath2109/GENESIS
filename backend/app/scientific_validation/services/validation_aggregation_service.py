from __future__ import annotations

from app.scientific_validation.schemas.enums import (
    EvidenceStrength,
    FailureSeverity,
    OverallRecommendation,
    ReproducibilityStatus,
    ValidationLevel,
    ValidationStatus,
)
from app.scientific_validation.schemas.validation import (
    CriterionResult,
    DownstreamValidationPayload,
    ValidationAssessment,
    ValidationRunRecord,
)


class ValidationAggregationService:
    """Explicit, non-compensatory validation aggregation and downstream handoff builder."""

    def aggregate(
        self,
        run: ValidationRunRecord,
        results: list[CriterionResult],
    ) -> tuple[ValidationAssessment, DownstreamValidationPayload]:
        passed = [r for r in results if r.status == ValidationStatus.PASS]
        failed = [r for r in results if r.status == ValidationStatus.FAIL]
        partial = [r for r in results if r.status == ValidationStatus.PARTIAL]
        inconclusive = [r for r in results if r.status == ValidationStatus.INCONCLUSIVE]
        not_run = [r for r in results if r.status == ValidationStatus.NOT_RUN]
        needs_human = [r for r in results if r.status == ValidationStatus.NEEDS_HUMAN_REVIEW]
        blocked = [r for r in results if r.status == ValidationStatus.BLOCKED]

        blocking_issues = [
            r.summary
            for r in results
            if r.status in (ValidationStatus.FAIL, ValidationStatus.BLOCKED)
            and r.severity == FailureSeverity.BLOCKING
        ]
        major_issues = [
            r.summary
            for r in results
            if r.status in (ValidationStatus.FAIL, ValidationStatus.INCONCLUSIVE, ValidationStatus.NEEDS_HUMAN_REVIEW)
            and r.severity == FailureSeverity.MAJOR
        ]
        minor_issues = [
            r.summary
            for r in results
            if r.status in (ValidationStatus.PARTIAL, ValidationStatus.FAIL)
            and r.severity in (FailureSeverity.MODERATE, FailureSeverity.MINOR)
        ]

        # Explicit non-compensatory decision rules
        if blocked or blocking_issues:
            recommendation = (
                OverallRecommendation.BLOCKED
                if blocked
                else OverallRecommendation.VALIDATION_FAILED
            )
            rationale = (
                "One or more BLOCKING criteria failed or were blocked; "
                "unrelated passing checks cannot override blocking failures."
            )
        elif needs_human:
            recommendation = OverallRecommendation.NEEDS_HUMAN_REVIEW
            rationale = "Human expert review is required for unresolved critical concerns."
        elif failed:
            recommendation = OverallRecommendation.VALIDATION_FAILED
            rationale = f"{len(failed)} criterion/criteria failed."
        elif inconclusive and not passed and not partial:
            recommendation = OverallRecommendation.INSUFFICIENT_EVIDENCE
            rationale = "All evaluated criteria were inconclusive due to missing evidence or inputs."
        elif partial or inconclusive:
            recommendation = OverallRecommendation.VALIDATION_PARTIAL
            rationale = (
                "Some checks passed, while others remain partial or inconclusive due to "
                "missing empirical data, parameters, or evidence."
            )
        elif passed:
            recommendation = OverallRecommendation.VALIDATION_PASSED_WITHIN_SCOPE
            rationale = (
                f"All {len(passed)} applicable criteria passed within the stated scope; "
                "this does not constitute universal scientific truth."
            )
        else:
            recommendation = OverallRecommendation.INCONCLUSIVE
            rationale = "No applicable validation criteria produced a decisive result."

        evid_results = [r for r in results if r.level == ValidationLevel.EVIDENCE]
        if any(r.status == ValidationStatus.FAIL for r in evid_results):
            evid_strength = EvidenceStrength.CONTRADICTORY_SUPPORT
        elif any(r.status == ValidationStatus.PASS for r in evid_results) and not any(
            r.status in (ValidationStatus.PARTIAL, ValidationStatus.INCONCLUSIVE) for r in evid_results
        ):
            evid_strength = EvidenceStrength.MODERATE_SUPPORT
        elif evid_results:
            evid_strength = EvidenceStrength.LIMITED_SUPPORT
        else:
            evid_strength = EvidenceStrength.INSUFFICIENT_EVIDENCE

        repro_results = [r for r in results if r.level == ValidationLevel.REPRODUCIBILITY]
        if not repro_results:
            repro_status = ReproducibilityStatus.NOT_ASSESSED
        elif all(r.status == ValidationStatus.PASS for r in repro_results):
            repro_status = ReproducibilityStatus.REPRODUCIBLE
        elif any(r.status == ValidationStatus.PASS for r in repro_results):
            repro_status = ReproducibilityStatus.PARTIALLY_REPRODUCIBLE
        else:
            repro_status = ReproducibilityStatus.INSUFFICIENT_INFORMATION

        limitations = list(
            dict.fromkeys(lim for r in results for lim in r.limitations)
        )
        if not limitations:
            limitations.append(
                "Scoped machine validation only; not equivalent to independent experimental replication."
            )

        assessment = ValidationAssessment(
            total_criteria=len(results),
            passed_count=len(passed),
            failed_count=len(failed),
            partial_count=len(partial),
            inconclusive_count=len(inconclusive),
            not_run_count=len(not_run),
            needs_human_review_count=len(needs_human),
            blocked_count=len(blocked),
            evidence_strength=evid_strength,
            reproducibility_status=repro_status,
            blocking_issues=blocking_issues,
            major_issues=major_issues,
            minor_issues=minor_issues,
            evidence_limitations=limitations,
            overall_recommendation=recommendation,
            decision_rationale=rationale,
            scope_statement=run.scope,
        )

        downstream = DownstreamValidationPayload(
            reporting_handoff={
                "validation_id": run.validation_id,
                "target_type": run.target_type.value,
                "target_id": run.target_id,
                "scope": run.scope,
                "recommendation": recommendation.value,
                "passed_count": len(passed),
                "failed_count": len(failed),
                "inconclusive_count": len(inconclusive),
                "blocking_issues": blocking_issues,
                "limitations": limitations,
                "human_review_status": run.human_review.status.value,
            },
            memory_handoff={
                "validation_id": run.validation_id,
                "version": run.version,
                "target_type": run.target_type.value,
                "target_id": run.target_id,
                "recommendation": recommendation.value,
                "reproducibility_status": repro_status.value,
                "evidence_strength": evid_strength.value,
                "previous_validation_id": run.previous_validation_id,
            },
            benchmarking_handoff={
                "validation_id": run.validation_id,
                "criteria_executed": [r.criterion_id for r in results],
                "outcomes": {r.criterion_id: r.status.value for r in results},
                "levels_covered": sorted({r.level.value for r in results}),
            },
        )
        return assessment, downstream
