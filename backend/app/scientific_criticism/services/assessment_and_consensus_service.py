from __future__ import annotations

from collections import Counter

from app.scientific_criticism.schemas.assessment import (
    ConsensusAnalysis,
    DimensionAssessment,
    DownstreamCriticismPayload,
    FinalAssessment,
)
from app.scientific_criticism.schemas.criticism import ArgumentRecord, CriticismRecord
from app.scientific_criticism.schemas.enums import (
    ArgumentPosition,
    ConsensusCategory,
    CriticismCategory,
    CriticismSeverity,
    QualitativeRating,
    ReadinessRecommendation,
    ResolutionStatus,
)
from app.scientific_criticism.schemas.review import ScientificReviewRecord


class AssessmentAndConsensusService:
    """Computes disagreement-preserving consensus, qualitative assessments, and Module 12/13 payloads."""

    def analyze_consensus(
        self,
        criticisms: list[CriticismRecord],
        arguments: list[ArgumentRecord],
    ) -> ConsensusAnalysis:
        support_args = [a for a in arguments if a.position == ArgumentPosition.SUPPORT]
        oppose_args = [
            a
            for a in arguments
            if a.position in (ArgumentPosition.OPPOSE, ArgumentPosition.REQUEST_MORE_EVIDENCE, ArgumentPosition.ALTERNATIVE)
        ]

        # Detect correlated evidence (multiple criticisms/arguments citing same source_id)
        source_counts = Counter(
            ref.source_id
            for c in criticisms
            for ref in c.evidence_refs
            if ref.source_id
        )
        correlated_warnings = [
            f"Multiple findings ({cnt}) reference the same source '{sid}'; do not treat as independent evidence."
            for sid, cnt in source_counts.items()
            if cnt > 2
        ]

        open_critical_major = [
            c
            for c in criticisms
            if c.resolution_status != ResolutionStatus.RESOLVED
            and c.severity in (CriticismSeverity.CRITICAL, CriticismSeverity.MAJOR)
        ]

        if not criticisms and not arguments:
            cat = ConsensusCategory.INSUFFICIENT_INFORMATION
        elif open_critical_major and support_args:
            cat = ConsensusCategory.MIXED_ASSESSMENT
        elif len(open_critical_major) >= 2 and not support_args:
            cat = ConsensusCategory.STRONG_DISAGREEMENT
        elif open_critical_major:
            cat = ConsensusCategory.PARTIAL_AGREEMENT
        else:
            cat = ConsensusCategory.STRONG_AGREEMENT

        return ConsensusAnalysis(
            category=cat,
            areas_of_agreement=[a.claim for a in support_args[:5]],
            areas_of_disagreement=[c.description for c in open_critical_major[:5]] + [a.claim for a in oppose_args[:3]],
            correlated_evidence_warnings=correlated_warnings,
            unresolved_questions=[c.recommended_action for c in open_critical_major[:5]],
        )

    def build_final_assessment(
        self,
        review: ScientificReviewRecord,
    ) -> tuple[FinalAssessment, DownstreamCriticismPayload]:
        criticisms = review.criticisms
        unresolved = [c for c in criticisms if c.resolution_status != ResolutionStatus.RESOLVED]
        resolved = [c for c in criticisms if c.resolution_status == ResolutionStatus.RESOLVED]

        critical_findings = [
            c.description for c in unresolved if c.severity == CriticismSeverity.CRITICAL
        ]
        major_findings = [
            c.description for c in unresolved if c.severity == CriticismSeverity.MAJOR
        ]
        minor_findings = [
            c.description
            for c in unresolved
            if c.severity in (CriticismSeverity.MODERATE, CriticismSeverity.MINOR, CriticismSeverity.INFORMATIONAL)
        ]

        def _rate(cats: set[CriticismCategory], present: bool) -> QualitativeRating:
            if not present:
                return QualitativeRating.NOT_APPLICABLE
            matching = [c for c in unresolved if c.category in cats]
            if any(c.severity == CriticismSeverity.CRITICAL for c in matching):
                return QualitativeRating.WEAK
            if any(c.severity == CriticismSeverity.MAJOR for c in matching):
                return QualitativeRating.WEAK
            if matching:
                return QualitativeRating.ADEQUATE
            return QualitativeRating.STRONG

        dimensions = [
            DimensionAssessment(
                dimension="Evidence adequacy",
                rating=_rate({CriticismCategory.MISSING_EVIDENCE, CriticismCategory.UNSUPPORTED_CLAIM}, bool(review.hypothesis_ids)),
                rationale="Evaluated based on linked literature and document provenance.",
            ),
            DimensionAssessment(
                dimension="Mathematical consistency",
                rating=_rate({CriticismCategory.MATHEMATICAL_ERROR}, bool(review.mathematical_analysis_ids)),
                rationale="Evaluated from Module 08 symbolic, dimensional, and constraint outputs.",
            ),
            DimensionAssessment(
                dimension="Statistical & experimental adequacy",
                rating=_rate(
                    {
                        CriticismCategory.STATISTICAL_WEAKNESS,
                        CriticismCategory.INSUFFICIENT_SAMPLE_SIZE,
                        CriticismCategory.MISSING_CONTROL,
                    },
                    bool(review.experiment_design_ids),
                ),
                rationale="Evaluated from Module 09 controls, sample-size inputs, and statistical plans.",
            ),
            DimensionAssessment(
                dimension="Numerical reliability",
                rating=_rate(
                    {CriticismCategory.NUMERICAL_INSTABILITY, CriticismCategory.INCOMPLETE_VALIDATION},
                    bool(review.simulation_ids),
                ),
                rationale="Evaluated from Module 10 solver convergence and validation status.",
            ),
            DimensionAssessment(
                dimension="Safety & ethical readiness",
                rating=_rate(
                    {CriticismCategory.SAFETY_CONCERN, CriticismCategory.ETHICAL_CONCERN},
                    bool(review.experiment_design_ids),
                ),
                rationale="Evaluated from Module 09 safety screening and human approval status.",
            ),
        ]

        has_safety = any(
            c.category in (CriticismCategory.SAFETY_CONCERN, CriticismCategory.ETHICAL_CONCERN)
            for c in unresolved
        )
        if critical_findings:
            readiness = ReadinessRecommendation.NOT_READY_FOR_VALIDATION
        elif has_safety:
            readiness = ReadinessRecommendation.REQUIRES_HUMAN_REVIEW
        elif major_findings:
            readiness = ReadinessRecommendation.REQUIRES_MAJOR_REVISION
        elif minor_findings:
            readiness = ReadinessRecommendation.READY_AFTER_MINOR_REVISION
        else:
            readiness = ReadinessRecommendation.READY_FOR_SCIENTIFIC_VALIDATION

        assessment = FinalAssessment(
            readiness=readiness,
            dimension_assessments=dimensions,
            critical_findings=critical_findings,
            major_findings=major_findings,
            minor_findings=minor_findings,
            resolved_criticism_ids=[c.criticism_id for c in resolved],
            unresolved_criticism_ids=[c.criticism_id for c in unresolved],
            evidence_limitations=[
                c.description
                for c in unresolved
                if c.category in (CriticismCategory.MISSING_EVIDENCE, CriticismCategory.INCOMPLETE_VALIDATION)
            ],
            recommended_revisions=[c.recommended_action for c in unresolved[:8]],
            additional_work_required=[c.recommended_action for c in unresolved if c.severity in (CriticismSeverity.CRITICAL, CriticismSeverity.MAJOR)],
            human_review_required=(bool(critical_findings) or has_safety or bool(major_findings)),
            confidence_explanation=(
                f"Assessment synthesized {len(criticisms)} criticism(s) across {len(review.selected_reviewers)} reviewer role(s); "
                "readiness reflects structural and methodological review, not empirical truth."
            ),
        )

        downstream = DownstreamCriticismPayload(
            validation_handoff={
                "review_id": review.review_id,
                "target_type": review.target_type.value,
                "target_id": review.target_id,
                "readiness": readiness.value,
                "critical_findings": critical_findings,
                "major_findings": major_findings,
                "unresolved_criticism_ids": assessment.unresolved_criticism_ids,
                "resolved_criticism_ids": assessment.resolved_criticism_ids,
                "human_review_status": review.human_review.status.value,
            },
            reporting_handoff={
                "review_id": review.review_id,
                "title": review.title,
                "consensus": review.consensus.model_dump(mode="json") if review.consensus else {},
                "readiness": readiness.value,
                "dimension_assessments": [d.model_dump(mode="json") for d in dimensions],
                "alternative_explanations": [
                    a.model_dump(mode="json") for a in review.alternative_explanations
                ],
                "recommended_revisions": assessment.recommended_revisions,
            },
        )
        return assessment, downstream
