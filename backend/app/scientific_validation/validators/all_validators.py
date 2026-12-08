from __future__ import annotations

import math
import uuid

from app.experiment_design.schemas.safety import SafetyReviewStatus
from app.experiment_design.schemas.sample_size import SampleSizeStatus
from app.scientific_criticism.schemas.enums import CriticismSeverity, ResolutionStatus
from app.scientific_reasoning.engines.dimensional_analysis_engine import (
    DimensionalAnalysisEngine,
)
from app.scientific_reasoning.engines.numerical_engine import NumericalEngine
from app.scientific_reasoning.engines.statistical_engine import StatisticalEngine
from app.scientific_reasoning.engines.symbolic_engine import parse_equation_or_expr
from app.scientific_reasoning.schemas.analysis import AnalysisStatus
from app.scientific_simulation.schemas.simulation_result import (
    SimulationStatus,
)
from app.scientific_simulation.schemas.simulation_result import (
    ValidationStatus as SimValidationStatus,
)
from app.scientific_validation.schemas.enums import (
    FailureSeverity,
    ValidationLevel,
    ValidationStatus,
    ValidationTargetType,
)
from app.scientific_validation.schemas.validation import CriterionResult
from app.scientific_validation.validators.base import BaseValidator, ValidationContext


def _rid() -> str:
    return f"vres_{uuid.uuid4().hex[:10]}"


class StructuralValidator(BaseValidator):
    level = ValidationLevel.STRUCTURAL

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        has_any = bool(
            ctx.claims
            or ctx.hypotheses
            or ctx.math_analyses
            or ctx.experiments
            or ctx.simulations
            or ctx.statistical_inputs
        )
        if not has_any:
            return [
                CriterionResult(
                    result_id=_rid(),
                    validation_id=ctx.validation_id,
                    target_type=ctx.target_type,
                    target_id=ctx.target_id,
                    level=self.level,
                    criterion_id="STRUCT-01",
                    criterion_name="Target Artifact Presence",
                    status=ValidationStatus.FAIL,
                    severity=FailureSeverity.BLOCKING,
                    summary="No valid scientific target artifacts found for validation.",
                    explanation="Validation requires at least one resolved claim, hypothesis, model, dataset, experiment, or simulation.",
                    method="structural_schema_check",
                )
            ]

        results: list[CriterionResult] = [
            CriterionResult(
                result_id=_rid(),
                validation_id=ctx.validation_id,
                target_type=ctx.target_type,
                target_id=ctx.target_id,
                level=self.level,
                criterion_id="STRUCT-01",
                criterion_name="Target Artifact Presence",
                status=ValidationStatus.PASS,
                severity=FailureSeverity.INFORMATIONAL,
                summary="Required target artifacts are present and schema-valid.",
                explanation=f"Resolved {len(ctx.hypotheses)} hypothesis(es), {len(ctx.math_analyses)} math analysis(es), {len(ctx.experiments)} experiment(s), {len(ctx.simulations)} simulation(s).",
                method="structural_schema_check",
            )
        ]

        # Check Module 11 unresolved blocking criticisms if present
        for rev in ctx.reviews:
            open_crit = [
                c
                for c in rev.criticisms
                if c.severity == CriticismSeverity.CRITICAL
                and c.resolution_status != ResolutionStatus.RESOLVED
            ]
            if open_crit:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.INTEGRATED,
                        target_id=rev.review_id,
                        level=self.level,
                        criterion_id="STRUCT-02",
                        criterion_name="Unresolved Critical Criticisms (Module 11)",
                        status=ValidationStatus.NEEDS_HUMAN_REVIEW,
                        severity=FailureSeverity.MAJOR,
                        summary=f"{len(open_crit)} unresolved CRITICAL criticism(s) from review '{rev.review_id}'.",
                        explanation="; ".join(c.description for c in open_crit[:3]),
                        method="module11_criticism_cross_check",
                        input_references=[rev.review_id],
                    )
                )
        return results


class ProvenanceValidator(BaseValidator):
    level = ValidationLevel.PROVENANCE

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        for claim in ctx.claims:
            if not claim.source_id and not claim.evidence_refs:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.CLAIM,
                        target_id=claim.claim_id,
                        level=self.level,
                        criterion_id="PROV-01",
                        criterion_name="Claim Source Provenance",
                        status=ValidationStatus.FAIL,
                        severity=FailureSeverity.MAJOR,
                        summary=f"Claim '{claim.claim_id}' lacks source_id and evidence_refs.",
                        explanation="Untraceable claims cannot pass provenance validation.",
                        method="provenance_reference_check",
                    )
                )
            else:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.CLAIM,
                        target_id=claim.claim_id,
                        level=self.level,
                        criterion_id="PROV-01",
                        criterion_name="Claim Source Provenance",
                        status=ValidationStatus.PASS,
                        severity=FailureSeverity.INFORMATIONAL,
                        summary=f"Claim '{claim.claim_id}' has traceable source reference(s).",
                        explanation="Verified non-empty source_id or evidence_refs.",
                        method="provenance_reference_check",
                        evidence_references=claim.evidence_refs,
                    )
                )

        for hyp in ctx.hypotheses:
            has_prov = bool(hyp.paper_ids or hyp.document_ids or hyp.supporting_evidence)
            results.append(
                CriterionResult(
                    result_id=_rid(),
                    validation_id=ctx.validation_id,
                    target_type=ValidationTargetType.HYPOTHESIS,
                    target_id=hyp.hypothesis_id,
                    level=self.level,
                    criterion_id="PROV-02",
                    criterion_name="Hypothesis Literature/Document Provenance",
                    status=ValidationStatus.PASS if has_prov else ValidationStatus.PARTIAL,
                    severity=FailureSeverity.MODERATE if not has_prov else FailureSeverity.INFORMATIONAL,
                    summary=(
                        "Hypothesis has linked literature/document provenance."
                        if has_prov
                        else "Hypothesis lacks linked paper_ids, document_ids, or supporting_evidence."
                    ),
                    explanation="Checked Module 07 provenance fields.",
                    method="provenance_reference_check",
                    input_references=[hyp.hypothesis_id],
                )
            )
        return results


class EvidenceValidator(BaseValidator):
    level = ValidationLevel.EVIDENCE

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        for claim in ctx.claims:
            supporting = [r for r in claim.evidence_refs if r.support_role == "supporting"]
            contradictory = [r for r in claim.evidence_refs if r.support_role == "contradictory"]
            unique_sources = {r.source_id for r in supporting}

            if contradictory and not supporting:
                status = ValidationStatus.FAIL
                sev = FailureSeverity.MAJOR
                summary = f"Claim '{claim.claim_id}' is contradicted by {len(contradictory)} source(s) with no supporting evidence."
            elif contradictory:
                status = ValidationStatus.PARTIAL
                sev = FailureSeverity.MODERATE
                summary = f"Claim '{claim.claim_id}' has mixed evidence ({len(supporting)} supporting vs {len(contradictory)} contradictory)."
            elif not supporting:
                status = ValidationStatus.INCONCLUSIVE
                sev = FailureSeverity.MAJOR
                summary = f"Claim '{claim.claim_id}' has no supporting evidence references."
            else:
                status = ValidationStatus.PASS
                sev = FailureSeverity.INFORMATIONAL
                summary = f"Claim '{claim.claim_id}' supported by {len(unique_sources)} distinct source identifier(s)."

            warnings = []
            if len(supporting) > len(unique_sources):
                warnings.append(
                    "Duplicate source_id references detected; repeated citations are not counted as independent studies."
                )

            results.append(
                CriterionResult(
                    result_id=_rid(),
                    validation_id=ctx.validation_id,
                    target_type=ValidationTargetType.CLAIM,
                    target_id=claim.claim_id,
                    level=self.level,
                    criterion_id="EVID-01",
                    criterion_name="Claim Evidence Support & Independence",
                    status=status,
                    severity=sev,
                    summary=summary,
                    explanation="Evaluated supporting vs contradictory references and deduplicated source identifiers.",
                    method="evidence_independence_check",
                    evidence_references=claim.evidence_refs,
                    warnings=warnings,
                )
            )

        for hyp in ctx.hypotheses:
            if not hyp.falsification_criteria:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.HYPOTHESIS,
                        target_id=hyp.hypothesis_id,
                        level=self.level,
                        criterion_id="EVID-02",
                        criterion_name="Hypothesis Testability & Falsifiability",
                        status=ValidationStatus.FAIL,
                        severity=FailureSeverity.MAJOR,
                        summary=f"Hypothesis '{hyp.hypothesis_id}' lacks explicit falsification criteria.",
                        explanation="A scientific hypothesis must define observable conditions that would falsify it.",
                        method="hypothesis_falsifiability_check",
                        input_references=[hyp.hypothesis_id],
                    )
                )
            else:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.HYPOTHESIS,
                        target_id=hyp.hypothesis_id,
                        level=self.level,
                        criterion_id="EVID-02",
                        criterion_name="Hypothesis Testability & Falsifiability",
                        status=ValidationStatus.PASS,
                        severity=FailureSeverity.INFORMATIONAL,
                        summary="Hypothesis defines falsification criteria (structural testability only; not empirical confirmation).",
                        explanation=f"Verified {len(hyp.falsification_criteria)} falsification criterion(a).",
                        method="hypothesis_falsifiability_check",
                        input_references=[hyp.hypothesis_id],
                        limitations=["Testability does not imply the hypothesis has been empirically confirmed."],
                    )
                )
        return results


class MathematicalValidator(BaseValidator):
    level = ValidationLevel.MATHEMATICAL

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        dim_engine = DimensionalAnalysisEngine()
        num_engine = NumericalEngine()

        for analysis in ctx.math_analyses:
            if analysis.status == AnalysisStatus.MATHEMATICAL_INCONSISTENCY:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.MATHEMATICAL_MODEL,
                        target_id=analysis.analysis_id,
                        level=self.level,
                        criterion_id="MATH-01",
                        criterion_name="Independent Equation & Dimensional Verification",
                        status=ValidationStatus.FAIL,
                        severity=FailureSeverity.BLOCKING,
                        summary=f"Mathematical analysis '{analysis.analysis_id}' contains inconsistencies.",
                        explanation=analysis.explanation,
                        method="module08_reverification",
                        input_references=[analysis.analysis_id],
                    )
                )
                continue

            if not analysis.equations:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.MATHEMATICAL_MODEL,
                        target_id=analysis.analysis_id,
                        level=self.level,
                        criterion_id="MATH-01",
                        criterion_name="Independent Equation & Dimensional Verification",
                        status=ValidationStatus.INCONCLUSIVE,
                        severity=FailureSeverity.MAJOR,
                        summary="No mathematical equations present to verify.",
                        explanation="Missing equations prevent mathematical verification.",
                        method="module08_reverification",
                        input_references=[analysis.analysis_id],
                    )
                )
                continue

            # Independently re-run dimensional and numerical checks via Module 08
            unit_map = {v.symbol: v.unit for v in analysis.variables if v.unit}
            val_map = {v.symbol: v.value for v in analysis.variables if v.value is not None}
            dim_failed = False
            num_verified = False

            for eq in analysis.equations:
                if unit_map:
                    dim_res = dim_engine.check_equation_consistency(eq.expression, unit_map)
                    if dim_res.status == "INCONSISTENT":
                        dim_failed = True
                try:
                    lhs, rhs = parse_equation_or_expr(eq.expression)
                    target_expr = rhs if rhs is not None else lhs
                    recomputed = num_engine.evaluate(str(target_expr), val_map)
                    lhs_key = str(lhs) if rhs is not None else eq.name
                    if lhs_key in analysis.numerical_results:
                        diff = abs(recomputed - float(analysis.numerical_results[lhs_key]))
                        if diff <= 1e-6:
                            num_verified = True
                except Exception:
                    pass

            if dim_failed:
                status = ValidationStatus.FAIL
                sev = FailureSeverity.BLOCKING
                summary = f"Independent dimensional check failed for '{analysis.analysis_id}'."
            elif analysis.missing_parameters:
                status = ValidationStatus.PARTIAL
                sev = FailureSeverity.MODERATE
                summary = f"Equations syntactically valid, but missing parameters: {', '.join(analysis.missing_parameters)}."
            elif num_verified:
                status = ValidationStatus.PASS
                sev = FailureSeverity.INFORMATIONAL
                summary = f"Independently verified equations and numerical evaluation for '{analysis.analysis_id}'."
            else:
                status = ValidationStatus.PARTIAL
                sev = FailureSeverity.MINOR
                summary = f"Verified equation structure for '{analysis.analysis_id}', but full numerical replay was incomplete."

            results.append(
                CriterionResult(
                    result_id=_rid(),
                    validation_id=ctx.validation_id,
                    target_type=ValidationTargetType.MATHEMATICAL_MODEL,
                    target_id=analysis.analysis_id,
                    level=self.level,
                    criterion_id="MATH-01",
                    criterion_name="Independent Equation & Dimensional Verification",
                    status=status,
                    severity=sev,
                    summary=summary,
                    explanation="Re-executed Module 08 dimensional and numerical evaluation checks.",
                    method="module08_independent_replay",
                    input_references=[analysis.analysis_id],
                    limitations=["Mathematical verification does not validate physical realism of model assumptions."],
                )
            )
        return results


class StatisticalValidator(BaseValidator):
    level = ValidationLevel.STATISTICAL

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        stat_engine = StatisticalEngine()

        for idx, stat_in in enumerate(ctx.statistical_inputs, start=1):
            try:
                recomputed = stat_engine.analyze(
                    method=stat_in.method,
                    x=stat_in.x,
                    y=stat_in.y,
                    alpha=stat_in.alpha,
                )
                mismatch = False
                details = f"Recomputed {stat_in.method} (n={recomputed.sample_size})."
                if stat_in.reported_p_value is not None and recomputed.p_value is not None:
                    if abs(stat_in.reported_p_value - recomputed.p_value) > 1e-4:
                        mismatch = True
                        details += f" Reported p={stat_in.reported_p_value} differs from recomputed p={recomputed.p_value:.6g}."
                if stat_in.reported_effect_size is not None and recomputed.effect_size is not None:
                    if abs(stat_in.reported_effect_size - recomputed.effect_size) > 1e-4:
                        mismatch = True
                        details += f" Reported effect={stat_in.reported_effect_size} differs from recomputed={recomputed.effect_size:.6g}."

                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.STATISTICAL_RESULT,
                        target_id=f"stat_{idx}",
                        level=self.level,
                        criterion_id="STAT-01",
                        criterion_name="Independent Statistical Calculation Replay",
                        status=ValidationStatus.FAIL if mismatch else ValidationStatus.PASS,
                        severity=FailureSeverity.BLOCKING if mismatch else FailureSeverity.INFORMATIONAL,
                        summary=(
                            "Reported statistical values do not match recomputed values from raw data."
                            if mismatch
                            else f"Statistical analysis '{stat_in.method}' independently verified from raw data."
                        ),
                        explanation=details,
                        method=f"module08_statistical_replay:{stat_in.method}",
                        limitations=recomputed.limitations,
                    )
                )
            except Exception as exc:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.STATISTICAL_RESULT,
                        target_id=f"stat_{idx}",
                        level=self.level,
                        criterion_id="STAT-01",
                        criterion_name="Independent Statistical Calculation Replay",
                        status=ValidationStatus.FAIL,
                        severity=FailureSeverity.MAJOR,
                        summary=f"Statistical validation failed for '{stat_in.method}': {exc}",
                        explanation=str(exc),
                        method=f"module08_statistical_replay:{stat_in.method}",
                    )
                )

        for exp in ctx.experiments:
            if exp.sample_size_plan and exp.sample_size_plan.status == SampleSizeStatus.INSUFFICIENT_INPUTS:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        level=self.level,
                        criterion_id="STAT-02",
                        criterion_name="Sample-Size Plan Adequacy",
                        status=ValidationStatus.INCONCLUSIVE,
                        severity=FailureSeverity.MAJOR,
                        summary=f"Sample-size plan for '{exp.design_id}' lacks required assumptions.",
                        explanation=f"Missing: {', '.join(exp.sample_size_plan.missing_parameters)}.",
                        method="module09_sample_size_check",
                        input_references=[exp.design_id],
                    )
                )
        return results


class ExperimentalValidator(BaseValidator):
    level = ValidationLevel.EXPERIMENTAL

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        for exp in ctx.experiments:
            if exp.safety_review.safety_status == SafetyReviewStatus.REJECTED:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        level=self.level,
                        criterion_id="EXP-01",
                        criterion_name="Experiment Safety & Execution Readiness",
                        status=ValidationStatus.BLOCKED,
                        severity=FailureSeverity.BLOCKING,
                        summary=f"Experiment '{exp.design_id}' was rejected by safety/ethics review.",
                        explanation=exp.safety_review.review_notes or "Safety review rejected.",
                        method="module09_safety_gate_check",
                        input_references=[exp.design_id],
                    )
                )
            elif exp.execution_status == "PROPOSED_NOT_EXECUTED" and not ctx.experimental_observations:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        level=self.level,
                        criterion_id="EXP-02",
                        criterion_name="Empirical Execution & Observation Status",
                        status=ValidationStatus.PARTIAL,
                        severity=FailureSeverity.MODERATE,
                        summary=f"Experiment '{exp.design_id}' is a proposed design only; no experimental observations supplied.",
                        explanation="Design readiness can be checked, but empirical confirmation requires actual execution data.",
                        method="experimental_execution_status_check",
                        input_references=[exp.design_id],
                        limitations=["Proposed design has not been physically executed."],
                    )
                )
            elif ctx.experimental_observations:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.EXPERIMENT_DESIGN,
                        target_id=exp.design_id,
                        level=self.level,
                        criterion_id="EXP-02",
                        criterion_name="Empirical Execution & Observation Status",
                        status=ValidationStatus.PASS,
                        severity=FailureSeverity.INFORMATIONAL,
                        summary=f"Experimental observations supplied for {len(ctx.experimental_observations)} variable(s).",
                        explanation="Verified presence of empirical observation series for comparison.",
                        method="experimental_data_presence_check",
                        input_references=[exp.design_id],
                    )
                )
        return results


class SimulationValidator(BaseValidator):
    level = ValidationLevel.SIMULATION

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        for sim in ctx.simulations:
            if sim.status != SimulationStatus.COMPLETED:
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.SIMULATION,
                        target_id=sim.simulation_id,
                        level=self.level,
                        criterion_id="SIM-01",
                        criterion_name="Simulation Execution & Solver Convergence",
                        status=ValidationStatus.FAIL,
                        severity=FailureSeverity.BLOCKING,
                        summary=f"Simulation '{sim.simulation_id}' did not complete cleanly (status={sim.status.value}).",
                        explanation="; ".join(sim.errors) or "Solver execution failed or timed out.",
                        method="module10_diagnostics_check",
                        input_references=[sim.simulation_id],
                    )
                )
                continue

            has_obs = bool(ctx.experimental_observations)
            if has_obs and sim.runs:
                primary = sim.runs[0]
                rmse_vals: list[str] = []
                for var, obs in (ctx.experimental_observations or {}).items():
                    if var in primary.series and obs:
                        sim_s = primary.series[var]
                        n = min(len(sim_s), len(obs))
                        if n > 0:
                            rmse = math.sqrt(sum((sim_s[i] - obs[i]) ** 2 for i in range(n)) / n)
                            rmse_vals.append(f"{var}: RMSE={rmse:.4g}")
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.SIMULATION,
                        target_id=sim.simulation_id,
                        level=self.level,
                        criterion_id="SIM-02",
                        criterion_name="Simulation Experimental Comparison",
                        status=ValidationStatus.PASS if rmse_vals else ValidationStatus.INCONCLUSIVE,
                        severity=FailureSeverity.INFORMATIONAL if rmse_vals else FailureSeverity.MODERATE,
                        summary=(
                            f"Compared simulation '{sim.simulation_id}' against supplied observations ({', '.join(rmse_vals)})."
                            if rmse_vals
                            else "Supplied experimental observations did not overlap simulated series variables."
                        ),
                        explanation="Computed quantitative RMSE against supplied observations.",
                        method="simulation_vs_experiment_rmse",
                        input_references=[sim.simulation_id],
                    )
                )
            else:
                num_ok = sim.validation_report.validation_status in (
                    SimValidationStatus.NUMERICALLY_VERIFIED,
                    SimValidationStatus.EXPERIMENTALLY_COMPARED,
                )
                results.append(
                    CriterionResult(
                        result_id=_rid(),
                        validation_id=ctx.validation_id,
                        target_type=ValidationTargetType.SIMULATION,
                        target_id=sim.simulation_id,
                        level=self.level,
                        criterion_id="SIM-01",
                        criterion_name="Numerical Solver Verification (Not Experimental Validation)",
                        status=ValidationStatus.PARTIAL if num_ok else ValidationStatus.INCONCLUSIVE,
                        severity=FailureSeverity.MODERATE,
                        summary=f"Simulation '{sim.simulation_id}' is numerically verified only; no experimental observations supplied for physical validation.",
                        explanation=f"Module 10 validation_status={sim.validation_report.validation_status.value}.",
                        method="module10_verification_audit",
                        input_references=[sim.simulation_id],
                        limitations=["Numerical verification does not validate physical model accuracy."],
                    )
                )
        return results


class ReproducibilityValidator(BaseValidator):
    level = ValidationLevel.REPRODUCIBILITY

    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        results: list[CriterionResult] = []
        for sim in ctx.simulations:
            repro = sim.reproducibility
            has_core = bool(repro.model_hash and repro.solver_method and repro.software_versions)
            results.append(
                CriterionResult(
                    result_id=_rid(),
                    validation_id=ctx.validation_id,
                    target_type=ValidationTargetType.SIMULATION,
                    target_id=sim.simulation_id,
                    level=self.level,
                    criterion_id="REPRO-01",
                    criterion_name="Computational Reproducibility Metadata",
                    status=ValidationStatus.PASS if has_core else ValidationStatus.PARTIAL,
                    severity=FailureSeverity.INFORMATIONAL if has_core else FailureSeverity.MINOR,
                    summary=(
                        f"Simulation '{sim.simulation_id}' preserves model_hash={repro.model_hash}, solver={repro.solver_method}, and software versions."
                        if has_core
                        else f"Simulation '{sim.simulation_id}' has incomplete reproducibility metadata."
                    ),
                    explanation="Audited ReproducibilityMetadata completeness.",
                    method="reproducibility_metadata_audit",
                    input_references=[sim.simulation_id],
                    limitations=[repro.reproducibility_guarantee],
                )
            )
        return results


ALL_VALIDATORS: dict[ValidationLevel, BaseValidator] = {
    ValidationLevel.STRUCTURAL: StructuralValidator(),
    ValidationLevel.PROVENANCE: ProvenanceValidator(),
    ValidationLevel.EVIDENCE: EvidenceValidator(),
    ValidationLevel.MATHEMATICAL: MathematicalValidator(),
    ValidationLevel.STATISTICAL: StatisticalValidator(),
    ValidationLevel.EXPERIMENTAL: ExperimentalValidator(),
    ValidationLevel.SIMULATION: SimulationValidator(),
    ValidationLevel.REPRODUCIBILITY: ReproducibilityValidator(),
}
