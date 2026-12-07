from __future__ import annotations

import uuid

from app.scientific_criticism.config import get_criticism_config
from app.scientific_criticism.exceptions import (
    DebateRoundLimitExceededError,
    InvalidRebuttalError,
)
from app.scientific_criticism.reviewers import ALL_REVIEWERS, ReviewContext
from app.scientific_criticism.schemas.assessment import ReviewerExecutionSummary
from app.scientific_criticism.schemas.criticism import (
    AlternativeExplanationRecord,
    ArgumentRecord,
    CriticismRecord,
    DebateRoundRecord,
    RebuttalRecord,
)
from app.scientific_criticism.schemas.enums import (
    ArgumentPosition,
    CriticismSeverity,
    EvidenceSupportType,
    ResolutionStatus,
    ReviewerRole,
)
from app.scientific_criticism.schemas.request import AddRebuttalRequest


class DebateAndRebuttalService:
    """Executes independent reviews, bounded debate rounds, deduplication, and rebuttal evaluation."""

    def run_debate(
        self,
        ctx: ReviewContext,
        selected_roles: list[ReviewerRole],
        max_rounds: int,
    ) -> tuple[
        list[ReviewerExecutionSummary],
        list[CriticismRecord],
        list[ArgumentRecord],
        list[DebateRoundRecord],
        list[AlternativeExplanationRecord],
        list[str],
    ]:
        cfg = get_criticism_config()
        if max_rounds > cfg.max_debate_rounds:
            raise DebateRoundLimitExceededError(
                f"Requested debate rounds ({max_rounds}) exceed limit ({cfg.max_debate_rounds})."
            )

        roles = selected_roles[: cfg.max_reviewers]
        summaries: list[ReviewerExecutionSummary] = []
        raw_criticisms: list[CriticismRecord] = []
        all_arguments: list[ArgumentRecord] = []
        alt_explanations: list[AlternativeExplanationRecord] = []
        warnings: list[str] = list(ctx.context_warnings)

        # Round 1: Independent review by each selected reviewer
        for role in roles:
            reviewer = ALL_REVIEWERS.get(role)
            if reviewer is None:
                summaries.append(
                    ReviewerExecutionSummary(role=role, succeeded=False, error="Reviewer not registered.")
                )
                warnings.append(f"Reviewer '{role.value}' is unavailable.")
                continue
            try:
                res = reviewer.review(ctx)
                crits = res.criticisms[: cfg.max_criticisms_per_reviewer]
                args = res.arguments[: cfg.max_arguments_per_round]
                raw_criticisms.extend(crits)
                all_arguments.extend(args)
                alt_explanations.extend(res.alternative_explanations)
                summaries.append(
                    ReviewerExecutionSummary(
                        role=role,
                        succeeded=True,
                        criticisms_count=len(crits),
                        arguments_count=len(args),
                    )
                )
            except Exception as exc:
                summaries.append(
                    ReviewerExecutionSummary(role=role, succeeded=False, error=str(exc))
                )
                warnings.append(f"Reviewer '{role.value}' failed: {exc}")

        deduped_criticisms = self._deduplicate_criticisms(raw_criticisms)
        rounds: list[DebateRoundRecord] = [
            DebateRoundRecord(
                round_number=1,
                objective="Independent multi-perspective scientific review and criticism extraction.",
                participants=roles,
                arguments=all_arguments[: cfg.max_arguments_per_round],
                rebuttals=[],
                unresolved_disagreements=[
                    c.description for c in deduped_criticisms if c.severity in (CriticismSeverity.CRITICAL, CriticismSeverity.MAJOR)
                ],
                status="COMPLETED",
            )
        ]

        # Subsequent bounded debate rounds: challenge/qualify unresolved critical & major criticisms
        for r_num in range(2, max_rounds + 1):
            unresolved = [
                c
                for c in deduped_criticisms
                if c.resolution_status == ResolutionStatus.OPEN
                and c.severity in (CriticismSeverity.CRITICAL, CriticismSeverity.MAJOR)
            ]
            if not unresolved:
                break

            round_args: list[ArgumentRecord] = []
            for crit in unresolved[:5]:
                round_args.append(
                    ArgumentRecord(
                        argument_id=f"arg_{uuid.uuid4().hex[:10]}",
                        round_number=r_num,
                        position=ArgumentPosition.REQUEST_MORE_EVIDENCE,
                        claim=f"Round {r_num} follow-up on {crit.criticism_id}: {crit.description}",
                        reasoning_summary=f"Requires {crit.recommended_action}",
                        evidence_refs=crit.evidence_refs,
                        reviewer_role=crit.reviewer_role,
                        target_id=crit.target_id,
                        confidence_rationale="Unresolved major/critical finding carried into follow-up round.",
                    )
                )
            all_arguments.extend(round_args)
            rounds.append(
                DebateRoundRecord(
                    round_number=r_num,
                    objective=f"Bounded follow-up examination of {len(unresolved)} unresolved major/critical finding(s).",
                    participants=roles,
                    arguments=round_args,
                    rebuttals=[],
                    unresolved_disagreements=[c.description for c in unresolved],
                    status="BOUNDED_STOP" if r_num == max_rounds else "COMPLETED",
                )
            )

        return summaries, deduped_criticisms, all_arguments, rounds, alt_explanations, warnings

    def evaluate_rebuttal(
        self,
        criticism: CriticismRecord,
        request: AddRebuttalRequest,
        responder: str,
    ) -> tuple[RebuttalRecord, CriticismRecord]:
        summary_lower = request.response_summary.strip().lower()
        if len(summary_lower) < 10:
            raise InvalidRebuttalError("Rebuttal response_summary is too brief to address the criticism.")

        has_supporting_evidence = any(
            ref.support_type in (EvidenceSupportType.DIRECT_SUPPORT, EvidenceSupportType.INDIRECT_SUPPORT)
            for ref in request.evidence_refs
        )
        addresses_points = bool(request.addressed_points) or any(
            word in summary_lower
            for word in criticism.target_id.lower().split("_") + [criticism.category.value.lower().split("_")[0]]
        )

        if not addresses_points and not has_supporting_evidence:
            outcome = "NOT_RESOLVE"
            new_status = ResolutionStatus.OPEN
            rationale = "Rebuttal did not directly address the criticism points or supply supporting evidence."
        elif has_supporting_evidence and addresses_points and criticism.severity != CriticismSeverity.CRITICAL:
            outcome = "FULLY_RESOLVE"
            new_status = ResolutionStatus.RESOLVED
            rationale = "Rebuttal addressed the criticism with traceable supporting evidence."
        elif has_supporting_evidence:
            outcome = "PARTIALLY_RESOLVE"
            new_status = (
                ResolutionStatus.NEEDS_HUMAN_REVIEW
                if criticism.severity == CriticismSeverity.CRITICAL
                else ResolutionStatus.PARTIALLY_RESOLVED
            )
            rationale = (
                "Supporting evidence supplied, but critical or remaining issues require human/further verification."
            )
        else:
            outcome = "NEEDS_MORE_EVIDENCE"
            new_status = ResolutionStatus.NEEDS_MORE_EVIDENCE
            rationale = "Rebuttal acknowledged the issue but lacked traceable supporting evidence."

        rebuttal = RebuttalRecord(
            rebuttal_id=f"reb_{uuid.uuid4().hex[:10]}",
            criticism_id=criticism.criticism_id,
            responder=responder,
            response_summary=request.response_summary,
            addressed_points=request.addressed_points,
            evidence_refs=request.evidence_refs,
            unresolved_issues=[] if new_status == ResolutionStatus.RESOLVED else [criticism.recommended_action],
            outcome=outcome,  # type: ignore[arg-type]
            assessment_rationale=rationale,
        )
        updated_crit = criticism.model_copy(
            update={
                "resolution_status": new_status,
                "resolution_notes": f"Rebuttal {rebuttal.rebuttal_id} ({outcome}): {rationale}",
            }
        )
        return rebuttal, updated_crit

    @staticmethod
    def _deduplicate_criticisms(criticisms: list[CriticismRecord]) -> list[CriticismRecord]:
        seen: set[tuple[str, str, str]] = set()
        unique: list[CriticismRecord] = []
        for c in criticisms:
            key = (c.target_id, c.category.value, c.description.strip().lower())
            if key not in seen:
                seen.add(key)
                unique.append(c)
        return unique
