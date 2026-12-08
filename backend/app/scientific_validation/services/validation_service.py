from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.scientific_validation.exceptions import (
    InvalidHumanValidationTransitionError,
    RevalidationConflictError,
    UnauthorizedValidationReviewError,
)
from app.scientific_validation.schemas.enums import (
    HumanValidationStatus,
    ValidationLevel,
    ValidationRunStatus,
)
from app.scientific_validation.schemas.request import (
    CreateValidationRequest,
    HumanValidationDecisionRequest,
    RevalidateRequest,
)
from app.scientific_validation.schemas.response import (
    CompareValidationsResponse,
    ValidationComparisonEntry,
)
from app.scientific_validation.schemas.validation import (
    CriterionResult,
    ValidationRunRecord,
)
from app.scientific_validation.services.validation_aggregation_service import (
    ValidationAggregationService,
)
from app.scientific_validation.services.validation_context_service import (
    ValidationContextService,
)
from app.scientific_validation.validators import ALL_VALIDATORS


class ScientificValidationService:
    """Orchestrates validation planning, multi-level checks, aggregation, human review, and revalidation."""

    def __init__(
        self,
        context_service: ValidationContextService | None = None,
        aggregation_service: ValidationAggregationService | None = None,
    ) -> None:
        self.context_service = context_service or ValidationContextService()
        self.aggregation_service = aggregation_service or ValidationAggregationService()

    def create_run_record(self, request: CreateValidationRequest) -> ValidationRunRecord:
        levels = list(request.requested_levels) or list(ValidationLevel)
        vid = f"val_{uuid.uuid4().hex[:12]}"
        return ValidationRunRecord(
            validation_id=vid,
            target_type=request.target_type,
            target_id=request.target_id,
            hypothesis_ids=list(request.hypothesis_ids),
            mathematical_analysis_ids=list(request.mathematical_analysis_ids),
            experiment_design_ids=list(request.experiment_design_ids),
            simulation_ids=list(request.simulation_ids),
            review_ids=list(request.review_ids),
            research_id=request.research_id,
            scope=request.scope,
            requested_levels=levels,
            status=ValidationRunStatus.CREATED,
            claims=list(request.claims),
            statistical_inputs=list(request.statistical_inputs),
            experimental_observations=request.experimental_observations,
            audit_log=[f"Validation run created at {datetime.now(UTC).isoformat()}"],
        )

    async def execute_run(
        self,
        db: AsyncSession,
        run: ValidationRunRecord,
        owner_id: str | None = None,
    ) -> ValidationRunRecord:
        ctx = await self.context_service.build_context(db, run, owner_id=owner_id)
        all_results: list[CriterionResult] = []
        warnings = list(ctx.context_warnings)
        validator_failed = False

        for level in run.requested_levels:
            validator = ALL_VALIDATORS.get(level)
            if validator is None:
                warnings.append(f"No validator registered for level '{level.value}'.")
                continue
            try:
                all_results.extend(validator.validate(ctx))
            except Exception as exc:
                validator_failed = True
                warnings.append(f"Validator '{level.value}' raised error: {exc}")

        assessment, downstream = self.aggregation_service.aggregate(run, all_results)
        run.results = all_results
        run.assessment = assessment
        run.downstream = downstream
        run.warnings = warnings
        run.status = (
            ValidationRunStatus.PARTIALLY_COMPLETED
            if validator_failed
            else ValidationRunStatus.COMPLETED
        )
        run.completed_at = datetime.now(UTC)
        run.audit_log.append(
            f"Executed {len(run.requested_levels)} level(s), evaluated {len(all_results)} criterion/criteria -> {assessment.overall_recommendation.value}."
        )
        return run

    def apply_human_review(
        self,
        run: ValidationRunRecord,
        request: HumanValidationDecisionRequest,
        reviewer_id: str,
    ) -> ValidationRunRecord:
        if not reviewer_id or not reviewer_id.strip():
            raise UnauthorizedValidationReviewError(
                "Authenticated human reviewer identity is required."
            )

        allowed = {
            HumanValidationStatus.NOT_REVIEWED: {
                HumanValidationStatus.PENDING_REVIEW,
                HumanValidationStatus.UNDER_REVIEW,
                HumanValidationStatus.APPROVED_WITHIN_SCOPE,
                HumanValidationStatus.REVISION_REQUIRED,
                HumanValidationStatus.REJECTED,
            },
            HumanValidationStatus.PENDING_REVIEW: {
                HumanValidationStatus.UNDER_REVIEW,
                HumanValidationStatus.APPROVED_WITHIN_SCOPE,
                HumanValidationStatus.REVISION_REQUIRED,
                HumanValidationStatus.REJECTED,
            },
            HumanValidationStatus.UNDER_REVIEW: {
                HumanValidationStatus.APPROVED_WITHIN_SCOPE,
                HumanValidationStatus.REVISION_REQUIRED,
                HumanValidationStatus.REJECTED,
            },
            HumanValidationStatus.REVISION_REQUIRED: {
                HumanValidationStatus.UNDER_REVIEW,
                HumanValidationStatus.APPROVED_WITHIN_SCOPE,
                HumanValidationStatus.REJECTED,
            },
            HumanValidationStatus.APPROVED_WITHIN_SCOPE: {
                HumanValidationStatus.UNDER_REVIEW,
                HumanValidationStatus.REVISION_REQUIRED,
                HumanValidationStatus.REJECTED,
            },
            HumanValidationStatus.REJECTED: {
                HumanValidationStatus.UNDER_REVIEW,
                HumanValidationStatus.REVISION_REQUIRED,
            },
        }
        cur = run.human_review.status
        if request.status != cur and request.status not in allowed.get(cur, set()):
            raise InvalidHumanValidationTransitionError(
                f"Cannot transition human validation from {cur.value} to {request.status.value}."
            )

        run.human_review.status = request.status
        run.human_review.reviewer_id = reviewer_id
        run.human_review.reviewed_at = datetime.now(UTC)
        if request.comments:
            run.human_review.comments = request.comments
        run.audit_log.append(
            f"Human validation review recorded by {reviewer_id}: {request.status.value}."
        )
        return run

    def create_revalidation_record(
        self,
        previous: ValidationRunRecord,
        request: RevalidateRequest,
    ) -> ValidationRunRecord:
        if previous.status == ValidationRunStatus.CREATED:
            raise RevalidationConflictError(
                "Cannot revalidate a validation run that has not been executed yet."
            )
        new_id = f"val_{uuid.uuid4().hex[:12]}"
        levels = list(request.requested_levels) or list(previous.requested_levels)
        obs = (
            request.experimental_observations
            if request.experimental_observations is not None
            else previous.experimental_observations
        )
        return ValidationRunRecord(
            validation_id=new_id,
            target_type=previous.target_type,
            target_id=previous.target_id,
            hypothesis_ids=list(previous.hypothesis_ids),
            mathematical_analysis_ids=list(previous.mathematical_analysis_ids),
            experiment_design_ids=list(previous.experiment_design_ids),
            simulation_ids=list(previous.simulation_ids),
            review_ids=list(previous.review_ids),
            research_id=previous.research_id,
            scope=previous.scope,
            requested_levels=levels,
            status=ValidationRunStatus.CREATED,
            version=previous.version + 1,
            previous_validation_id=previous.validation_id,
            claims=list(previous.claims),
            statistical_inputs=list(previous.statistical_inputs),
            experimental_observations=obs,
            audit_log=[
                f"Revalidation v{previous.version + 1} from '{previous.validation_id}': {request.reason}"
            ],
        )

    @staticmethod
    def compare_runs(runs: list[ValidationRunRecord]) -> CompareValidationsResponse:
        entries = [
            ValidationComparisonEntry(
                validation_id=r.validation_id,
                version=r.version,
                target_id=r.target_id,
                overall_recommendation=(
                    r.assessment.overall_recommendation.value if r.assessment else None
                ),
                passed_count=r.assessment.passed_count if r.assessment else 0,
                failed_count=r.assessment.failed_count if r.assessment else 0,
                blocking_count=len(r.assessment.blocking_issues) if r.assessment else 0,
            )
            for r in runs
        ]
        return CompareValidationsResponse(
            entries=entries,
            comparison_notes=[
                "Validation comparison preserves immutable run versions and criteria counts."
            ],
        )
