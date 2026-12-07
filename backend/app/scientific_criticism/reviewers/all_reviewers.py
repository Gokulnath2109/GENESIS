from __future__ import annotations

import uuid

from app.experiment_design.schemas.experiment import StudyCategory
from app.experiment_design.schemas.safety import SafetyReviewStatus
from app.experiment_design.schemas.sample_size import SampleSizeStatus
from app.scientific_criticism.reviewers.base import (
    BaseReviewer,
    ReviewContext,
    ReviewerOutput,
    sanitize_untrusted_text,
)
from app.scientific_criticism.schemas.criticism import (
    AlternativeExplanationRecord,
    ArgumentRecord,
    CriticismRecord,
    EvidenceReference,
)
from app.scientific_criticism.schemas.enums import (
    ArgumentPosition,
    CriticismCategory,
    CriticismSeverity,
    EvidenceSupportType,
    ReviewerRole,
    ReviewTargetType,
)
from app.scientific_reasoning.schemas.analysis import AnalysisStatus
from app.scientific_simulation.schemas.simulation_result import (
    SimulationStatus,
    ValidationStatus,
)


def _cid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class MethodologyReviewer(BaseReviewer):
    role = ReviewerRole.METHODOLOGY

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for hyp in ctx.hypotheses:
            title_safe = sanitize_untrusted_text(hyp.title, 120)
            if not hyp.falsification_criteria:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.HYPOTHESIS,
                        target_id=hyp.hypothesis_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.METHODOLOGICAL_WEAKNESS,
                        severity=CriticismSeverity.MAJOR,
                        description=f"Hypothesis '{title_safe}' lacks explicit falsification criteria.",
                        challenged_claim=sanitize_untrusted_text(hyp.statement),
                        reason="Without falsifiable predictions, empirical tests cannot distinguish the hypothesis from null alternatives.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="hypothesis",
                                source_id=hyp.hypothesis_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="falsification_criteria list is empty.",
                            )
                        ],
                        scientific_impact="Prevents rigorous Popperian falsification in experimental validation.",
                        recommended_action="Define explicit observable outcomes that would falsify the hypothesis.",
                        confidence_rationale="Directly observed empty falsification_criteria field on HypothesisRecord.",
                    )
                )
            else:
                out.arguments.append(
                    ArgumentRecord(
                        argument_id=_cid("arg"),
                        position=ArgumentPosition.SUPPORT,
                        claim=f"Hypothesis '{title_safe}' specifies {len(hyp.falsification_criteria)} falsification criterion(a).",
                        reasoning_summary="Explicit falsification criteria support testability.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="hypothesis",
                                source_id=hyp.hypothesis_id,
                                support_type=EvidenceSupportType.DIRECT_SUPPORT,
                                relationship_note="Hypothesis defines falsification criteria.",
                            )
                        ],
                        reviewer_role=self.role,
                        target_id=hyp.hypothesis_id,
                        confidence_rationale="Verified non-empty falsification_criteria.",
                    )
                )
            if hyp.mechanism_is_speculative and hyp.proposed_mechanism:
                out.arguments.append(
                    ArgumentRecord(
                        argument_id=_cid("arg"),
                        position=ArgumentPosition.QUALIFY,
                        claim=f"Proposed mechanism in '{title_safe}' is marked speculative.",
                        reasoning_summary="Mechanistic link requires empirical verification rather than being assumed.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="hypothesis",
                                source_id=hyp.hypothesis_id,
                                support_type=EvidenceSupportType.CONTEXTUAL,
                                relationship_note="mechanism_is_speculative=True on HypothesisRecord.",
                            )
                        ],
                        reviewer_role=self.role,
                        target_id=hyp.hypothesis_id,
                        confidence_rationale="Flagged by Module 07 metadata.",
                    )
                )

        for exp in ctx.experiments:
            if exp.category == StudyCategory.OBSERVATIONAL_STUDY:
                out.arguments.append(
                    ArgumentRecord(
                        argument_id=_cid("arg"),
                        position=ArgumentPosition.QUALIFY,
                        claim=f"Design '{exp.design_id}' is observational; causal inference is restricted.",
                        reasoning_summary="Observational designs cannot rule out unmeasured confounding.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.CONTEXTUAL,
                                relationship_note="StudyCategory=OBSERVATIONAL_STUDY.",
                            )
                        ],
                        reviewer_role=self.role,
                        target_id=exp.design_id,
                        confidence_rationale="Determined from StudyCategory.",
                    )
                )
        return out


class MathematicalReviewer(BaseReviewer):
    role = ReviewerRole.MATHEMATICAL

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for analysis in ctx.math_analyses:
            if analysis.status == AnalysisStatus.MATHEMATICAL_INCONSISTENCY:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.MATHEMATICAL_MODEL,
                        target_id=analysis.analysis_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.MATHEMATICAL_ERROR,
                        severity=CriticismSeverity.CRITICAL,
                        description=f"Module 08 detected mathematical or dimensional inconsistency in '{analysis.analysis_id}'.",
                        challenged_claim=sanitize_untrusted_text(analysis.explanation),
                        reason="; ".join(analysis.warnings) or "Failed dimensional or constraint checks.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="math_analysis",
                                source_id=analysis.analysis_id,
                                support_type=EvidenceSupportType.CONTRADICTORY,
                                relationship_note="AnalysisStatus=MATHEMATICAL_INCONSISTENCY.",
                            )
                        ],
                        scientific_impact="Equations or units are mathematically invalid as formulated.",
                        recommended_action="Resolve unit mismatches or domain constraint violations in Module 08.",
                        confidence_rationale="Grounded in deterministic Module 08 verification output.",
                    )
                )
            elif analysis.missing_parameters:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.MATHEMATICAL_MODEL,
                        target_id=analysis.analysis_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.UNSUPPORTED_CLAIM,
                        severity=CriticismSeverity.MODERATE,
                        description=f"Mathematical model '{analysis.analysis_id}' is missing numeric values for: {', '.join(analysis.missing_parameters)}.",
                        challenged_claim="Quantitative model evaluation.",
                        reason="Missing parameters prevent full numerical and sensitivity verification.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="math_analysis",
                                source_id=analysis.analysis_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note=f"missing_parameters={analysis.missing_parameters}",
                            )
                        ],
                        scientific_impact="Quantitative predictions remain incomplete.",
                        recommended_action="Supply literature-backed or measured parameter values.",
                        confidence_rationale="Directly observed missing_parameters in Module 08 record.",
                    )
                )
            else:
                out.arguments.append(
                    ArgumentRecord(
                        argument_id=_cid("arg"),
                        position=ArgumentPosition.SUPPORT,
                        claim=f"Mathematical analysis '{analysis.analysis_id}' passed Module 08 consistency checks.",
                        reasoning_summary="Symbolic, dimensional, and constraint checks reported no contradictions.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="math_analysis",
                                source_id=analysis.analysis_id,
                                support_type=EvidenceSupportType.DIRECT_SUPPORT,
                                relationship_note=f"AnalysisStatus={analysis.status.value}.",
                            )
                        ],
                        reviewer_role=self.role,
                        target_id=analysis.analysis_id,
                        confidence_rationale="Verified via Module 08 output.",
                    )
                )
        return out


class StatisticalReviewer(BaseReviewer):
    role = ReviewerRole.STATISTICAL

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for exp in ctx.experiments:
            if exp.sample_size_plan and exp.sample_size_plan.status == SampleSizeStatus.INSUFFICIENT_INPUTS:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.INSUFFICIENT_SAMPLE_SIZE,
                        severity=CriticismSeverity.MAJOR,
                        description=f"Experiment '{exp.design_id}' lacks a prospective sample-size estimate.",
                        challenged_claim="Planned experimental replication adequacy.",
                        reason=f"Missing statistical planning inputs: {', '.join(exp.sample_size_plan.missing_parameters)}.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="SampleSizeStatus=INSUFFICIENT_INPUTS.",
                            )
                        ],
                        scientific_impact="Study may be underpowered to detect scientifically meaningful effects.",
                        recommended_action="Specify target power, alpha, and minimum meaningful effect size.",
                        confidence_rationale="Observed SampleSizeStatus.INSUFFICIENT_INPUTS.",
                    )
                )
            if exp.statistical_plan and exp.statistical_plan.significance_threshold is None:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.STATISTICAL_WEAKNESS,
                        severity=CriticismSeverity.MODERATE,
                        description=f"No pre-registered significance threshold (alpha) specified for '{exp.design_id}'.",
                        challenged_claim=exp.statistical_plan.proposed_test,
                        reason="Decision thresholds should be pre-registered prior to data collection to prevent post-hoc bias.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="statistical_plan.significance_threshold is None.",
                            )
                        ],
                        scientific_impact="Increases risk of flexible post-hoc inference.",
                        recommended_action="Pre-register alpha and multiple-comparison policy.",
                        confidence_rationale="Observed null significance_threshold in Module 09 record.",
                    )
                )
        return out


class ExperimentalDesignReviewer(BaseReviewer):
    role = ReviewerRole.EXPERIMENTAL_DESIGN

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for exp in ctx.experiments:
            if not exp.control_groups and exp.category != StudyCategory.OBSERVATIONAL_STUDY:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.MISSING_CONTROL,
                        severity=CriticismSeverity.MAJOR,
                        description=f"Experiment '{exp.design_id}' ({exp.category.value}) has no control or baseline group.",
                        challenged_claim=sanitize_untrusted_text(exp.primary_objective),
                        reason="Without a control/baseline comparator, treatment effects cannot be isolated.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="control_groups is empty.",
                            )
                        ],
                        scientific_impact="Severely weakens internal validity.",
                        recommended_action="Add a baseline, negative, or benchmark control condition.",
                        confidence_rationale="Directly observed empty control_groups.",
                    )
                )
            incomplete_meas = [m.outcome_variable for m in exp.measurements if "measurement_method" in m.missing_fields]
            if incomplete_meas:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.DATA_QUALITY_CONCERN,
                        severity=CriticismSeverity.MODERATE,
                        description=f"Measurement methods unspecified for outcome(s): {', '.join(incomplete_meas)}.",
                        challenged_claim="Outcome measurement plan.",
                        reason="Undefined measurement protocols reduce repeatability and instrument comparability.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="measurement_method missing in MeasurementSpec.",
                            )
                        ],
                        scientific_impact="Measurement precision and repeatability cannot be verified.",
                        recommended_action="Specify measurement instruments, calibration, and units.",
                        confidence_rationale="Observed missing_fields in Module 09 MeasurementSpec.",
                    )
                )
        return out


class SimulationReviewer(BaseReviewer):
    role = ReviewerRole.SIMULATION

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for sim in ctx.simulations:
            if sim.status in (SimulationStatus.FAILED, SimulationStatus.TIMED_OUT):
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.SIMULATION,
                        target_id=sim.simulation_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.NUMERICAL_INSTABILITY,
                        severity=CriticismSeverity.CRITICAL,
                        description=f"Simulation '{sim.simulation_id}' terminated with status {sim.status.value}.",
                        challenged_claim=f"Model '{sim.model_name}' numerical solution.",
                        reason="; ".join(sim.errors) or "Solver execution failed.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="simulation",
                                source_id=sim.simulation_id,
                                support_type=EvidenceSupportType.CONTRADICTORY,
                                relationship_note=f"SimulationStatus={sim.status.value}.",
                            )
                        ],
                        scientific_impact="No valid numerical predictions were produced.",
                        recommended_action="Inspect domain bounds, step size, and solver stability.",
                        confidence_rationale="Observed failed SimulationJobRecord status.",
                    )
                )
            elif sim.validation_report.validation_status != ValidationStatus.EXPERIMENTALLY_COMPARED:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.SIMULATION,
                        target_id=sim.simulation_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.INCOMPLETE_VALIDATION,
                        severity=CriticismSeverity.MODERATE,
                        description=f"Simulation '{sim.simulation_id}' has not been compared against experimental observations.",
                        challenged_claim=f"Simulated outputs for '{sim.model_name}'.",
                        reason=f"Validation status is {sim.validation_report.validation_status.value}; numerical execution does not equal physical validation.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="simulation",
                                source_id=sim.simulation_id,
                                support_type=EvidenceSupportType.CONTEXTUAL,
                                relationship_note=f"ValidationStatus={sim.validation_report.validation_status.value}.",
                            )
                        ],
                        scientific_impact="Predictions remain purely computational until benchmarked against empirical data.",
                        recommended_action="Supply independent experimental observations for Module 12 validation.",
                        confidence_rationale="Observed ValidationStatus in Module 10 record.",
                    )
                )
            if sim.runs and sim.runs[0].diagnostics.method == "euler":
                out.arguments.append(
                    ArgumentRecord(
                        argument_id=_cid("arg"),
                        position=ArgumentPosition.QUALIFY,
                        claim=f"Simulation '{sim.simulation_id}' used first-order Explicit Euler integration.",
                        reasoning_summary="Explicit Euler has O(dt) global truncation error and narrower stability region than RK4.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="simulation",
                                source_id=sim.simulation_id,
                                support_type=EvidenceSupportType.CONTEXTUAL,
                                relationship_note="diagnostics.method == 'euler'.",
                            )
                        ],
                        reviewer_role=self.role,
                        target_id=sim.simulation_id,
                        confidence_rationale="Directly observed solver method.",
                    )
                )
        return out


class LiteratureReviewer(BaseReviewer):
    role = ReviewerRole.LITERATURE

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for hyp in ctx.hypotheses:
            if not hyp.supporting_evidence and not hyp.paper_ids and not hyp.document_ids:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.HYPOTHESIS,
                        target_id=hyp.hypothesis_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.MISSING_EVIDENCE,
                        severity=CriticismSeverity.MAJOR,
                        description=f"Hypothesis '{sanitize_untrusted_text(hyp.title, 100)}' has no linked literature or document evidence.",
                        challenged_claim=sanitize_untrusted_text(hyp.statement),
                        reason="No paper_ids, document_ids, or supporting_evidence items are attached.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="hypothesis",
                                source_id=hyp.hypothesis_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="No literature provenance attached.",
                            )
                        ],
                        scientific_impact="Claim lacks traceable empirical or bibliographic grounding.",
                        recommended_action="Link supporting literature from Modules 03–05.",
                        confidence_rationale="Checked supporting_evidence, paper_ids, and document_ids.",
                    )
                )
            if hyp.contradictory_evidence:
                out.arguments.append(
                    ArgumentRecord(
                        argument_id=_cid("arg"),
                        position=ArgumentPosition.OPPOSE,
                        claim=f"Hypothesis '{sanitize_untrusted_text(hyp.title, 100)}' has {len(hyp.contradictory_evidence)} contradictory evidence item(s).",
                        reasoning_summary="Existing literature contains conflicting findings that must be reconciled.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="hypothesis",
                                source_id=hyp.hypothesis_id,
                                support_type=EvidenceSupportType.CONTRADICTORY,
                                relationship_note=f"{len(hyp.contradictory_evidence)} contradictory evidence item(s) recorded.",
                            )
                        ],
                        reviewer_role=self.role,
                        target_id=hyp.hypothesis_id,
                        confidence_rationale="Directly observed contradictory_evidence list.",
                    )
                )
        return out


class ReproducibilityReviewer(BaseReviewer):
    role = ReviewerRole.REPRODUCIBILITY

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for exp in ctx.experiments:
            if (
                exp.category not in (StudyCategory.OBSERVATIONAL_STUDY, StudyCategory.COMPUTATIONAL_EXPERIMENT)
                and exp.randomization_plan.seed is None
            ):
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.REPRODUCIBILITY_CONCERN,
                        severity=CriticismSeverity.MINOR,
                        description=f"Experiment '{exp.design_id}' lacks a recorded randomization seed.",
                        challenged_claim="Assignment reproducibility.",
                        reason="A documented RNG seed is required to reproduce allocation sequences.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.MISSING,
                                relationship_note="randomization_plan.seed is None.",
                            )
                        ],
                        scientific_impact="Allocation sequence cannot be deterministically regenerated.",
                        recommended_action="Record an explicit random_seed in the experiment plan.",
                        confidence_rationale="Observed null randomization_plan.seed.",
                    )
                )
        for sim in ctx.simulations:
            out.arguments.append(
                ArgumentRecord(
                    argument_id=_cid("arg"),
                    position=ArgumentPosition.SUPPORT,
                    claim=f"Simulation '{sim.simulation_id}' records model_hash={sim.reproducibility.model_hash} and solver={sim.reproducibility.solver_method}.",
                    reasoning_summary="Reproducibility metadata captures solver configuration and package versions.",
                    evidence_refs=[
                        EvidenceReference(
                            source_type="simulation",
                            source_id=sim.simulation_id,
                            support_type=EvidenceSupportType.DIRECT_SUPPORT,
                            relationship_note="ReproducibilityMetadata populated.",
                        )
                    ],
                    reviewer_role=self.role,
                    target_id=sim.simulation_id,
                    confidence_rationale="Verified ReproducibilityMetadata.",
                )
            )
        return out


class AlternativeExplanationReviewer(BaseReviewer):
    role = ReviewerRole.ALTERNATIVE_EXPLANATION

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for hyp in ctx.hypotheses:
            vars_list = [v.name for v in hyp.variables]
            out.alternative_explanations.append(
                AlternativeExplanationRecord(
                    explanation_id=_cid("alt"),
                    title=f"Unmeasured confounder or boundary-condition alternative to '{sanitize_untrusted_text(hyp.title, 80)}'",
                    description=(
                        "Predicted variation in the dependent outcome could arise from an unmodeled "
                        "confounding factor or regime-specific boundary condition rather than the proposed mechanism."
                    ),
                    scientific_rationale=(
                        f"Hypothesis '{hyp.hypothesis_id}' relies on {len(hyp.assumptions)} assumption(s); "
                        "relaxing any unverified assumption yields an alternative mechanistic interpretation."
                    ),
                    relevant_variables=vars_list,
                    missing_evidence=["Controlled perturbation isolating confounding covariates."],
                    assumptions=list(hyp.assumptions[:3]),
                    investigation_plan="Run randomized controlled or factorial comparison holding candidate confounders constant.",
                    is_speculative_proposal=True,
                    confidence_rationale="Constructed as a competing scientific proposal requiring empirical discrimination.",
                )
            )
            out.arguments.append(
                ArgumentRecord(
                    argument_id=_cid("arg"),
                    position=ArgumentPosition.ALTERNATIVE,
                    claim="Alternative confounding or boundary-driven explanation remains plausible.",
                    reasoning_summary="Competing mechanisms have not yet been experimentally ruled out.",
                    reviewer_role=self.role,
                    target_id=hyp.hypothesis_id,
                    confidence_rationale="Proposal generated from hypothesis assumptions.",
                )
            )
        return out


class SafetyEthicsReviewer(BaseReviewer):
    role = ReviewerRole.SAFETY_ETHICS

    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        out = ReviewerOutput()
        for exp in ctx.experiments:
            if exp.safety_review.safety_status == SafetyReviewStatus.REVIEW_REQUIRED:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.SAFETY_CONCERN,
                        severity=CriticismSeverity.MAJOR,
                        description=f"Experiment '{exp.design_id}' requires authorized human safety/ethics review.",
                        challenged_claim="Operational readiness for execution.",
                        reason=f"Detected risk categories: {', '.join(r.value for r in exp.safety_review.risk_categories)}.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.DIRECT_SUPPORT,
                                relationship_note="SafetyReviewStatus=REVIEW_REQUIRED.",
                            )
                        ],
                        scientific_impact="Execution is blocked until authorized human approval is recorded.",
                        recommended_action=f"Obtain approvals: {', '.join(exp.safety_review.required_approvals)}.",
                        confidence_rationale="Directly observed Module 09 SafetyReviewSpec.",
                    )
                )
            elif exp.safety_review.safety_status == SafetyReviewStatus.REJECTED:
                out.criticisms.append(
                    CriticismRecord(
                        criticism_id=_cid("crit"),
                        target_type=ReviewTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        reviewer_role=self.role,
                        category=CriticismCategory.SAFETY_CONCERN,
                        severity=CriticismSeverity.CRITICAL,
                        description=f"Experiment '{exp.design_id}' was REJECTED during safety/ethics review.",
                        challenged_claim="Experiment safety clearance.",
                        reason=exp.safety_review.review_notes or "Rejected by safety reviewer.",
                        evidence_refs=[
                            EvidenceReference(
                                source_type="experiment",
                                source_id=exp.design_id,
                                support_type=EvidenceSupportType.CONTRADICTORY,
                                relationship_note="SafetyReviewStatus=REJECTED.",
                            )
                        ],
                        scientific_impact="Cannot proceed to execution or validation.",
                        recommended_action="Redesign protocol to eliminate rejected hazards.",
                        confidence_rationale="Observed SafetyReviewStatus.REJECTED.",
                    )
                )
        return out


ALL_REVIEWERS: dict[ReviewerRole, BaseReviewer] = {
    ReviewerRole.METHODOLOGY: MethodologyReviewer(),
    ReviewerRole.MATHEMATICAL: MathematicalReviewer(),
    ReviewerRole.STATISTICAL: StatisticalReviewer(),
    ReviewerRole.EXPERIMENTAL_DESIGN: ExperimentalDesignReviewer(),
    ReviewerRole.SIMULATION: SimulationReviewer(),
    ReviewerRole.LITERATURE: LiteratureReviewer(),
    ReviewerRole.REPRODUCIBILITY: ReproducibilityReviewer(),
    ReviewerRole.ALTERNATIVE_EXPLANATION: AlternativeExplanationReviewer(),
    ReviewerRole.SAFETY_ETHICS: SafetyEthicsReviewer(),
}
