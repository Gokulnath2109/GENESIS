from __future__ import annotations

import math

import pytest

from app.experiment_design.exceptions import (
    FactorialDesignTooLargeError,
    InvalidFactorLevelsError,
    InvalidReviewTransitionError,
    SafetyReviewRequiredError,
)
from app.experiment_design.schemas.experiment import StudyCategory
from app.experiment_design.schemas.factors import FactorDefinition
from app.experiment_design.schemas.request import (
    ReviewDesignRequest,
    SampleSizeAssumptionsInput,
)
from app.experiment_design.schemas.safety import RiskCategory, SafetyReviewStatus
from app.experiment_design.schemas.sample_size import SampleSizeStatus
from app.experiment_design.schemas.variables import (
    ExperimentalVariable,
    ExperimentalVariableRole,
)
from app.experiment_design.services.control_and_randomization_service import (
    ControlAndRandomizationService,
)
from app.experiment_design.services.doe_engine import DOEEngine
from app.experiment_design.services.feasibility_and_safety_service import (
    SafetyReviewService,
)
from app.experiment_design.services.sample_size_service import SampleSizeService
from app.experiment_design.services.variable_mapping_service import (
    VariableMappingService,
)
from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisRecord,
    HypothesisScoreBreakdown,
    HypothesisVariable,
)


def test_doe_engine_factorial_fractional_ofat_and_bounds() -> None:
    doe = DOEEngine()
    f1 = FactorDefinition(factor_id="f1", name="Temperature", symbol="T", levels=[300, 350])
    f2 = FactorDefinition(factor_id="f2", name="Pressure", symbol="P", levels=[1.0, 2.0])
    f3 = FactorDefinition(factor_id="f3", name="Catalyst", symbol="C", levels=["A", "B"])

    full = doe.build_matrix([f1, f2], method="full_factorial")
    assert full.total_runs == 4
    assert full.is_fractional is False

    frac = doe.build_matrix([f1, f2, f3], method="fractional_factorial", allow_fractional=True)
    assert frac.total_runs == 4
    assert frac.is_fractional is True
    assert frac.alias_disclosure is not None

    with pytest.raises(InvalidFactorLevelsError):
        doe.build_matrix([f1, f2, f3], method="fractional_factorial", allow_fractional=False)

    ofat = doe.build_matrix([f1, f2], method="one_factor_at_a_time")
    assert ofat.total_runs == 3
    assert "interaction" in ofat.interaction_coverage.lower()

    rsm = doe.build_matrix([f1, f2], method="response_surface")
    assert rsm.total_runs == 9  # 4 corners + 4 axial + 1 center

    big_factors = [
        FactorDefinition(factor_id=f"bf{i}", name=f"F{i}", levels=[1, 2, 3, 4])
        for i in range(4)
    ]
    with pytest.raises(FactorialDesignTooLargeError):
        doe.build_matrix(big_factors, method="full_factorial")  # 256 > 64


def test_sample_size_service_accuracy_and_missing_inputs() -> None:
    svc = SampleSizeService()

    missing = svc.estimate(None)
    assert missing.status == SampleSizeStatus.INSUFFICIENT_INPUTS
    assert "effect_size" in missing.missing_parameters

    unsupported = svc.estimate(
        SampleSizeAssumptionsInput(
            analysis_type="mixed_effects_bayes",
            desired_power=0.8,
            alpha=0.05,
            effect_size=0.5,
        )
    )
    assert unsupported.status == SampleSizeStatus.UNSUPPORTED_MODEL

    # Independent check: two-sample mean, alpha=0.05 (z=1.959964), power=0.80 (z=0.841621), d=0.5
    # n_per_group = ceil(2 * (1.959964 + 0.841621)^2 / 0.25) = ceil(62.79) = 63
    est = svc.estimate(
        SampleSizeAssumptionsInput(
            analysis_type="two_sample_mean",
            desired_power=0.80,
            alpha=0.05,
            effect_size=0.5,
            attrition_rate=0.10,
        )
    )
    assert est.status == SampleSizeStatus.ESTIMATED
    assert est.estimated_per_group == 63
    assert est.estimated_total == 126
    assert est.adjusted_for_attrition == math.ceil(126 / 0.90)
    assert len(est.sensitivity_table) == 3

    corr = svc.estimate(
        SampleSizeAssumptionsInput(
            analysis_type="correlation",
            desired_power=0.80,
            alpha=0.05,
            effect_size=0.4,
        )
    )
    assert corr.status == SampleSizeStatus.ESTIMATED
    assert corr.estimated_total is not None and corr.estimated_total > 40


def test_variable_mapping_randomization_and_safety_governance() -> None:
    hyp = HypothesisRecord(
        hypothesis_id="hyp-test-1",
        title="Patient age and dosage affect recovery rate",
        statement="Higher dosage improves recovery, moderated by patient age.",
        category=HypothesisCategory.CAUSAL,
        domain="biomedical",
        research_question="Does dosage affect recovery?",
        problem_description="Evaluate clinical recovery.",
        proposed_relationship="Dosage -> Recovery",
        variables=[
            HypothesisVariable(name="patient_age", role="independent", unit="years"),
            HypothesisVariable(name="recovery_score", role="dependent", unit="points"),
        ],
        system_scope="Clinical cohort",
        mechanistic_rationale="Pharmacodynamic response.",
        score_breakdown=HypothesisScoreBreakdown(
            evidence_support=70.0,
            scientific_plausibility=80.0,
            novelty_estimate=50.0,
            specificity_score=75.0,
            testability_score=80.0,
            falsifiability_score=80.0,
            gap_relevance_score=65.0,
            feasibility_estimate=70.0,
            contradiction_risk=20.0,
            overall_prioritization_score=71.0,
            formula_explanation="Score",
        ),
        overall_score=71.0,
        evaluation_explanation="Test",
    )

    mapper = VariableMappingService()
    mapped = mapper.map_variables(
        hypothesis=hyp,
        math_analyses=[],
        user_variables=[
            ExperimentalVariable(
                variable_id="v1",
                name="dosage",
                role=ExperimentalVariableRole.INDEPENDENT,
                unit="mg",
                is_manipulable=True,
            )
        ],
    )
    assert "patient_age" in mapped.non_manipulable_factors

    rand_svc = ControlAndRandomizationService()
    r1 = rand_svc.build_randomization_plan(StudyCategory.CONTROLLED_EXPERIMENT, [], seed=123)
    r2 = rand_svc.build_randomization_plan(StudyCategory.CONTROLLED_EXPERIMENT, [], seed=123)
    assert r1.allocation_preview == r2.allocation_preview
    assert r1.seed == 123

    obs_rand = rand_svc.build_randomization_plan(StudyCategory.OBSERVATIONAL_STUDY, [])
    assert obs_rand.seed is None

    safety_svc = SafetyReviewService()
    screened = safety_svc.screen(StudyCategory.CONTROLLED_EXPERIMENT, "biomedical", "patient lithium electrolyte")
    assert RiskCategory.HUMAN_SUBJECTS in screened.risk_categories
    assert RiskCategory.CHEMICAL in screened.risk_categories
    assert screened.safety_status == SafetyReviewStatus.REVIEW_REQUIRED

    # Cannot approve without reviewer_credentials
    with pytest.raises(SafetyReviewRequiredError):
        safety_svc.apply_review(
            screened,
            ReviewDesignRequest(safety_status=SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER),
            reviewer_id="dr.smith@genesis.edu",
        )

    approved = safety_svc.apply_review(
        screened,
        ReviewDesignRequest(
            safety_status=SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER,
            reviewer_credentials="IRB-Chair-2026",
            review_notes="Approved with containment protocol.",
        ),
        reviewer_id="dr.smith@genesis.edu",
    )
    assert approved.safety_status == SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER
    assert approved.reviewed_by == "dr.smith@genesis.edu"

    # Cannot transition directly from NOT_APPLICABLE to APPROVED
    comp_screen = safety_svc.screen(StudyCategory.COMPUTATIONAL_EXPERIMENT, "physics", "ode")
    with pytest.raises(InvalidReviewTransitionError):
        safety_svc.apply_review(
            comp_screen,
            ReviewDesignRequest(
                safety_status=SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER,
                reviewer_credentials="Admin",
            ),
            reviewer_id="dr.smith@genesis.edu",
        )
