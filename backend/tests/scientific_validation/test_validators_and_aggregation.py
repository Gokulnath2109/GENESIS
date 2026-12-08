from __future__ import annotations

from app.experiment_design.schemas.experiment import (
    DesignScoreBreakdown,
    DesignStatus,
    ExperimentDesignRecord,
    FeasibilityAssessment,
    FeasibilityStatus,
    StudyCategory,
)
from app.scientific_reasoning.schemas.analysis import AnalysisStatus, ScientificAnalysisRecord
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.variable import ScientificVariable
from app.scientific_simulation.schemas.model import (
    ModelCategory,
    ModelEquationSpec,
    SimulationModelSpec,
)
from app.scientific_simulation.schemas.simulation_result import (
    NumericalDiagnostics,
    ReproducibilityMetadata,
    SimulationJobRecord,
    SimulationRunRecord,
    SimulationStatus,
    ValidationReport,
)
from app.scientific_simulation.schemas.simulation_result import (
    ValidationStatus as SimValidationStatus,
)
from app.scientific_validation.schemas.enums import (
    FailureSeverity,
    OverallRecommendation,
    ValidationLevel,
    ValidationStatus,
    ValidationTargetType,
)
from app.scientific_validation.schemas.validation import (
    CriterionResult,
    ScientificClaimInput,
    StatisticalDataInput,
    ValidationEvidenceRef,
    ValidationRunRecord,
)
from app.scientific_validation.services.validation_aggregation_service import (
    ValidationAggregationService,
)
from app.scientific_validation.validators import ALL_VALIDATORS, ValidationContext


def test_eight_validators_positive_negative_and_missing_info() -> None:
    claim_ok = ScientificClaimInput(
        claim_id="clm-1",
        text="Ionic conductivity increases with temperature.",
        source_id="doi:10.1000/a",
        evidence_refs=[
            ValidationEvidenceRef(source_type="paper", source_id="doi:10.1000/a", support_role="supporting"),
            ValidationEvidenceRef(source_type="paper", source_id="doi:10.1000/a", support_role="supporting"),
        ],
    )
    claim_missing = ScientificClaimInput(
        claim_id="clm-2",
        text="Unsupported claim with no refs.",
    )
    math_ok = ScientificAnalysisRecord(
        analysis_id="sci-ok",
        status=AnalysisStatus.ANALYSIS_COMPLETED,
        equations=[ScientificEquation(name="Ohms", expression="V = I * R")],
        variables=[
            ScientificVariable(symbol="V", name="Voltage", unit="V"),
            ScientificVariable(symbol="I", name="Current", unit="A", value=2.0),
            ScientificVariable(symbol="R", name="Resistance", unit="ohm", value=5.0),
        ],
        numerical_results={"V": 10.0},
        explanation="Verified",
    )
    stat_mismatch = StatisticalDataInput(
        method="pearson",
        x=[1.0, 2.0, 3.0, 4.0],
        y=[2.0, 4.0, 6.0, 8.0],
        reported_effect_size=0.1,  # actual is 1.0 -> mismatch!
    )
    exp_proposed = ExperimentDesignRecord(
        design_id="exp-1",
        title="Proposed Trial",
        description="Trial",
        category=StudyCategory.CONTROLLED_EXPERIMENT,
        status=DesignStatus.DESIGN_COMPLETED,
        execution_status="PROPOSED_NOT_EXECUTED",
        research_question="Test",
        domain="physics",
        primary_objective="Test",
        feasibility=FeasibilityAssessment(status=FeasibilityStatus.FEASIBLE),
        evaluation=DesignScoreBreakdown(
            hypothesis_alignment=80.0,
            scientific_suitability=80.0,
            internal_validity=80.0,
            measurement_quality=80.0,
            statistical_appropriateness=80.0,
            replication_adequacy=80.0,
            confounder_management=80.0,
            reproducibility=80.0,
            feasibility_score=80.0,
            safety_readiness=80.0,
            overall_design_score=80.0,
            formula_explanation="Score",
        ),
    )
    sim_rec = SimulationJobRecord(
        simulation_id="sim-1",
        model_name="Decay",
        category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
        status=SimulationStatus.COMPLETED,
        model_snapshot=SimulationModelSpec(
            name="Decay",
            category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
            equations=[ModelEquationSpec(target="y", expression="-k * y")],
        ),
        runs=[
            SimulationRunRecord(
                run_id="run-1",
                status=SimulationStatus.COMPLETED,
                series={"y": [10.0, 8.0, 6.0]},
                diagnostics=NumericalDiagnostics(method="rk4", converged=True),
            )
        ],
        validation_report=ValidationReport(validation_status=SimValidationStatus.NUMERICALLY_VERIFIED),
        reproducibility=ReproducibilityMetadata(
            model_hash="hash123",
            solver_method="rk4",
            software_versions={"python": "3.11.8"},
        ),
    )

    ctx = ValidationContext(
        validation_id="val-1",
        target_type=ValidationTargetType.INTEGRATED,
        target_id="clm-1",
        scope="Test scope",
        claims=(claim_ok, claim_missing),
        math_analyses=(math_ok,),
        experiments=(exp_proposed,),
        simulations=(sim_rec,),
        statistical_inputs=(stat_mismatch,),
    )

    evid_res = ALL_VALIDATORS[ValidationLevel.EVIDENCE].validate(ctx)
    assert evid_res[0].status == ValidationStatus.PASS
    assert any("Duplicate source_id" in w for w in evid_res[0].warnings)
    assert evid_res[1].status == ValidationStatus.INCONCLUSIVE

    math_res = ALL_VALIDATORS[ValidationLevel.MATHEMATICAL].validate(ctx)
    assert math_res[0].status == ValidationStatus.PASS

    stat_res = ALL_VALIDATORS[ValidationLevel.STATISTICAL].validate(ctx)
    assert stat_res[0].status == ValidationStatus.FAIL
    assert stat_res[0].severity == FailureSeverity.BLOCKING

    exp_res = ALL_VALIDATORS[ValidationLevel.EXPERIMENTAL].validate(ctx)
    assert exp_res[0].status == ValidationStatus.PARTIAL

    sim_res = ALL_VALIDATORS[ValidationLevel.SIMULATION].validate(ctx)
    assert sim_res[0].status == ValidationStatus.PARTIAL

    repro_res = ALL_VALIDATORS[ValidationLevel.REPRODUCIBILITY].validate(ctx)
    assert repro_res[0].status == ValidationStatus.PASS


def test_non_compensatory_aggregation_blocks_pass_on_blocking_failure() -> None:
    run = ValidationRunRecord(
        validation_id="val-agg",
        target_type=ValidationTargetType.MATHEMATICAL_MODEL,
        target_id="sci-1",
    )
    results = [
        CriterionResult(
            result_id=f"r{i}",
            validation_id="val-agg",
            target_type=ValidationTargetType.MATHEMATICAL_MODEL,
            target_id="sci-1",
            level=ValidationLevel.STRUCTURAL,
            criterion_id=f"C-{i}",
            criterion_name="Pass check",
            status=ValidationStatus.PASS,
            severity=FailureSeverity.INFORMATIONAL,
            summary="Passed",
            explanation="OK",
            method="test",
        )
        for i in range(5)
    ]
    results.append(
        CriterionResult(
            result_id="r-fail",
            validation_id="val-agg",
            target_type=ValidationTargetType.MATHEMATICAL_MODEL,
            target_id="sci-1",
            level=ValidationLevel.MATHEMATICAL,
            criterion_id="MATH-01",
            criterion_name="Dimensional Consistency",
            status=ValidationStatus.FAIL,
            severity=FailureSeverity.BLOCKING,
            summary="Dimensional mismatch",
            explanation="LHS != RHS",
            method="dim_check",
        )
    )

    assessment, downstream = ValidationAggregationService().aggregate(run, results)
    assert assessment.overall_recommendation == OverallRecommendation.VALIDATION_FAILED
    assert len(assessment.blocking_issues) == 1
    assert downstream.reporting_handoff["recommendation"] == "VALIDATION_FAILED"
