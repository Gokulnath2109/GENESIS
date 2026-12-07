from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.scientific_criticism.exceptions import (
    CriticismNotFoundError,
    InvalidHumanReviewTransitionError,
    UnauthorizedHumanReviewError,
)
from app.scientific_criticism.schemas.enums import (
    HumanReviewStatus,
    ReviewerRole,
    ReviewStatus,
    ReviewTargetType,
)
from app.scientific_criticism.schemas.request import (
    AddRebuttalRequest,
    CreateReviewRequest,
    HumanReviewDecisionRequest,
    ReassessReviewRequest,
)
from app.scientific_criticism.schemas.review import ScientificReviewRecord
from app.scientific_criticism.services.assessment_and_consensus_service import (
    AssessmentAndConsensusService,
)
from app.scientific_criticism.services.debate_and_rebuttal_service import (
    DebateAndRebuttalService,
)
from app.scientific_criticism.services.review_context_service import (
    ReviewContextService,
)


class ScientificCriticismService:
    """Orchestrates scientific review creation, multi-reviewer debate, rebuttals, and human review."""

    def __init__(
        self,
        context_service: ReviewContextService | None = None,
        debate_service: DebateAndRebuttalService | None = None,
        assessment_service: AssessmentAndConsensusService | None = None,
    ) -> None:
        self.context_service = context_service or ReviewContextService()
        self.debate_service = debate_service or DebateAndRebuttalService()
        self.assessment_service = assessment_service or AssessmentAndConsensusService()

    def create_review_record(self, request: CreateReviewRequest) -> ScientificReviewRecord:
        roles = list(request.selected_reviewers) or self._default_roles_for_target(request.target_type)
        review_id = f"rev_{uuid.uuid4().hex[:12]}"
        title = request.title or f"Scientific Review of {request.target_type.value} ({request.target_id})"
        return ScientificReviewRecord(
            review_id=review_id,
            title=title,
            domain=request.domain,
            target_type=request.target_type,
            target_id=request.target_id,
            hypothesis_ids=list(request.hypothesis_ids),
            mathematical_analysis_ids=list(request.mathematical_analysis_ids),
            experiment_design_ids=list(request.experiment_design_ids),
            simulation_ids=list(request.simulation_ids),
            research_id=request.research_id,
            status=ReviewStatus.CREATED,
            selected_reviewers=roles,
            max_debate_rounds=request.max_debate_rounds,
            objectives=list(request.objectives),
            audit_log=[f"Review created at {datetime.now(UTC).isoformat()}"],
        )

    async def execute_review(
        self,
        db: AsyncSession,
        review: ScientificReviewRecord,
        owner_id: str | None = None,
    ) -> ScientificReviewRecord:
        ctx = await self.context_service.build_context(db, review, owner_id=owner_id)
        (
            summaries,
            criticisms,
            arguments,
            rounds,
            alt_explanations,
            warnings,
        ) = self.debate_service.run_debate(ctx, review.selected_reviewers, review.max_debate_rounds)

        review.reviewer_summaries = summaries
        review.criticisms = criticisms
        review.arguments = arguments
        review.debate_rounds = rounds
        review.alternative_explanations = alt_explanations
        review.warnings = warnings

        review.consensus = self.assessment_service.analyze_consensus(criticisms, arguments)
        assessment, downstream = self.assessment_service.build_final_assessment(review)
        review.final_assessment = assessment
        review.downstream = downstream
        review.status = (
            ReviewStatus.PARTIALLY_COMPLETED
            if any(not s.succeeded for s in summaries)
            else ReviewStatus.COMPLETED
        )
        review.updated_at = datetime.now(UTC)
        review.audit_log.append(
            f"Executed {len(summaries)} reviewer(s) across {len(rounds)} debate round(s); status={review.status.value}."
        )
        return review

    def apply_rebuttal(
        self,
        review: ScientificReviewRecord,
        criticism_id: str,
        request: AddRebuttalRequest,
        responder: str,
    ) -> ScientificReviewRecord:
        idx = next(
            (i for i, c in enumerate(review.criticisms) if c.criticism_id == criticism_id),
            None,
        )
        if idx is None:
            raise CriticismNotFoundError(
                f"Criticism '{criticism_id}' not found in review '{review.review_id}'."
            )

        rebuttal, updated_crit = self.debate_service.evaluate_rebuttal(
            review.criticisms[idx], request, responder=responder
        )
        review.criticisms[idx] = updated_crit
        review.rebuttals.append(rebuttal)
        if review.debate_rounds:
            review.debate_rounds[-1].rebuttals.append(rebuttal)

        review.consensus = self.assessment_service.analyze_consensus(
            review.criticisms, review.arguments
        )
        assessment, downstream = self.assessment_service.build_final_assessment(review)
        review.final_assessment = assessment
        review.downstream = downstream
        review.updated_at = datetime.now(UTC)
        review.audit_log.append(
            f"Rebuttal '{rebuttal.rebuttal_id}' recorded by {responder} -> {rebuttal.outcome}."
        )
        return review

    def apply_human_review(
        self,
        review: ScientificReviewRecord,
        request: HumanReviewDecisionRequest,
        reviewer_id: str,
    ) -> ScientificReviewRecord:
        if not reviewer_id or not reviewer_id.strip():
            raise UnauthorizedHumanReviewError("Authenticated human reviewer identity is required.")

        allowed = {
            HumanReviewStatus.NOT_REVIEWED: {
                HumanReviewStatus.PENDING_REVIEW,
                HumanReviewStatus.UNDER_REVIEW,
                HumanReviewStatus.APPROVED_FOR_NEXT_STAGE,
                HumanReviewStatus.REVISION_REQUIRED,
                HumanReviewStatus.REJECTED,
            },
            HumanReviewStatus.PENDING_REVIEW: {
                HumanReviewStatus.UNDER_REVIEW,
                HumanReviewStatus.APPROVED_FOR_NEXT_STAGE,
                HumanReviewStatus.REVISION_REQUIRED,
                HumanReviewStatus.REJECTED,
            },
            HumanReviewStatus.UNDER_REVIEW: {
                HumanReviewStatus.APPROVED_FOR_NEXT_STAGE,
                HumanReviewStatus.REVISION_REQUIRED,
                HumanReviewStatus.REJECTED,
            },
            HumanReviewStatus.REVISION_REQUIRED: {
                HumanReviewStatus.UNDER_REVIEW,
                HumanReviewStatus.APPROVED_FOR_NEXT_STAGE,
                HumanReviewStatus.REJECTED,
            },
            HumanReviewStatus.APPROVED_FOR_NEXT_STAGE: {
                HumanReviewStatus.UNDER_REVIEW,
                HumanReviewStatus.REVISION_REQUIRED,
                HumanReviewStatus.REJECTED,
            },
            HumanReviewStatus.REJECTED: {
                HumanReviewStatus.UNDER_REVIEW,
                HumanReviewStatus.REVISION_REQUIRED,
            },
        }

        cur = review.human_review.status
        if request.status != cur and request.status not in allowed.get(cur, set()):
            raise InvalidHumanReviewTransitionError(
                f"Cannot transition human review from {cur.value} to {request.status.value}."
            )

        review.human_review.status = request.status
        review.human_review.reviewer_id = reviewer_id
        review.human_review.reviewed_at = datetime.now(UTC)
        if request.comments:
            review.human_review.comments = request.comments
        review.human_review.accepted_criticism_ids = list(request.accepted_criticism_ids)
        review.human_review.rejected_criticism_ids = list(request.rejected_criticism_ids)
        review.updated_at = datetime.now(UTC)
        review.audit_log.append(
            f"Human review recorded by {reviewer_id}: {request.status.value}."
        )
        return review

    async def reassess(
        self,
        db: AsyncSession,
        review: ScientificReviewRecord,
        request: ReassessReviewRequest,
        owner_id: str | None = None,
    ) -> ScientificReviewRecord:
        review.version += 1
        if request.max_debate_rounds is not None:
            review.max_debate_rounds = request.max_debate_rounds
        review.audit_log.append(f"Reassessment v{review.version}: {request.reason}")
        return await self.execute_review(db, review, owner_id=owner_id)

    @staticmethod
    def _default_roles_for_target(target_type: ReviewTargetType) -> list[ReviewerRole]:
        if target_type == ReviewTargetType.HYPOTHESIS:
            return [
                ReviewerRole.METHODOLOGY,
                ReviewerRole.LITERATURE,
                ReviewerRole.ALTERNATIVE_EXPLANATION,
            ]
        if target_type == ReviewTargetType.MATHEMATICAL_MODEL:
            return [
                ReviewerRole.MATHEMATICAL,
                ReviewerRole.REPRODUCIBILITY,
                ReviewerRole.ALTERNATIVE_EXPLANATION,
            ]
        if target_type == ReviewTargetType.EXPERIMENT_DESIGN:
            return [
                ReviewerRole.EXPERIMENTAL_DESIGN,
                ReviewerRole.STATISTICAL,
                ReviewerRole.METHODOLOGY,
                ReviewerRole.REPRODUCIBILITY,
                ReviewerRole.SAFETY_ETHICS,
            ]
        if target_type == ReviewTargetType.SIMULATION:
            return [
                ReviewerRole.SIMULATION,
                ReviewerRole.MATHEMATICAL,
                ReviewerRole.REPRODUCIBILITY,
                ReviewerRole.ALTERNATIVE_EXPLANATION,
            ]
        return list(ReviewerRole)
