import pytest
from pydantic import ValidationError

from app.hypothesis_generation.exceptions import InvalidReviewTransitionError
from app.hypothesis_generation.generators.base import (
    RawHypothesisCandidate,
    evaluate_gap_suitability,
)
from app.hypothesis_generation.schemas import (
    GapSuitabilityStatus,
    HypothesisCategory,
    HypothesisContext,
    HypothesisEvidenceItem,
    HypothesisEvidenceRole,
    HypothesisRecord,
    HypothesisReviewStatus,
    HypothesisScoreBreakdown,
    HypothesisVariable,
    RefineHypothesisRequest,
)
from app.hypothesis_generation.services.hypothesis_deduplication_service import (
    HypothesisDeduplicationService,
)
from app.hypothesis_generation.services.hypothesis_evaluation_service import (
    HypothesisEvaluationService,
)
from app.hypothesis_generation.services.hypothesis_refinement_service import (
    HypothesisRefinementService,
)
from app.hypothesis_generation.services.hypothesis_scoring_service import (
    HypothesisScoringService,
)
from app.hypothesis_generation.services.hypothesis_validation_service import (
    HypothesisValidationService,
)


def test_gap_suitability_and_schema_validation():
    assert evaluate_gap_suitability({"validation_status": "REJECTED"})[0] == GapSuitabilityStatus.NOT_HYPOTHESIS_SUITABLE
    assert evaluate_gap_suitability({"supporting_evidence": []})[0] == GapSuitabilityStatus.NEEDS_MORE_EVIDENCE
    assert evaluate_gap_suitability(
        {"supporting_evidence": [{"paper_id": "p1"}], "scientific_concepts": ["LLZO"]}
    )[0] == GapSuitabilityStatus.SUITABLE

    with pytest.raises(ValidationError):
        HypothesisVariable(name="temp", role="not_a_role")  # type: ignore[arg-type]


def test_quality_evaluation_and_deterministic_scoring():
    ev = HypothesisEvidenceItem(
        source_type="document_claim",
        paper_id="doi:10.1000/1",
        document_id="doc-1",
        role=HypothesisEvidenceRole.SUPPORTING,
        rationale="Direct experimental observation.",
    )
    valid_cand = RawHypothesisCandidate(
        title="Causal Effect of Ta Doping on LLZO Conductivity",
        statement="Under controlled sintering at 1100 C, Ta5+ substitution increases room-temperature Li-ion conductivity.",
        category=HypothesisCategory.CAUSAL,
        source_gap_ids=["gap-1"],
        problem_description="Air sensitivity and grain-boundary resistance.",
        scientific_concepts=["Ta5+", "Li-ion conductivity"],
        proposed_relationship="Ta5+ -> conductivity",
        variables=[
            HypothesisVariable(name="Ta5+ concentration", role="independent"),
            HypothesisVariable(name="Ionic conductivity", role="dependent"),
            HypothesisVariable(name="Grain size", role="confounding"),
        ],
        system_scope="Garnet solid electrolytes",
        expected_observations=["Conductivity increases with Ta5+ up to 0.5 mol."],
        falsification_criteria=["No conductivity change observed across controlled Ta5+ series."],
        supporting_evidence=[ev],
        mechanistic_rationale="Cubic phase stabilization.",
        alternative_explanations=["Sintering densification rather than lattice doping."],
    )

    passed, issues = HypothesisEvaluationService().evaluate(valid_cand)
    assert passed is True
    assert issues == []

    # Vague candidate without falsification fails quality gate
    vague = valid_cand.model_copy(
        update={
            "statement": "Properties will improve.",
            "variables": [],
            "falsification_criteria": [],
        }
    )
    v_passed, v_issues = HypothesisEvaluationService().evaluate(vague)
    assert v_passed is False
    assert len(v_issues) >= 2

    # Duplicate evidence must not inflate score
    scorer = HypothesisScoringService()
    ctx = HypothesisContext(research_question="LLZO conductivity", domain="Materials Science", gaps=[{"gap_id": "g1"}])
    s1 = scorer.score(valid_cand, ctx, quality_issues=[])
    dup_cand = valid_cand.model_copy(update={"supporting_evidence": [ev, ev.model_copy()]})
    s2 = scorer.score(dup_cand, ctx, quality_issues=[])
    assert s1[0] == s2[0]
    assert 0.0 <= s1[0] <= 100.0


def test_deduplication_refinement_and_review_transitions():
    base = RawHypothesisCandidate(
        title="Boundary Effect",
        statement="Conductivity decreases outside 298 K due to phase transition.",
        category=HypothesisCategory.BOUNDARY_CONDITION,
        problem_description="Thermal boundary",
        proposed_relationship="T moderates conductivity",
        variables=[HypothesisVariable(name="Temperature", role="moderating")],
        system_scope="LLZO",
        boundary_conditions=["298 K"],
        expected_observations=["Slope shifts"],
        falsification_criteria=["Invariant slope"],
        mechanistic_rationale="Thermal activation",
    )
    diff_bound = base.model_copy(update={"boundary_conditions": ["450 K"]})
    exact_dup = base.model_copy()

    deduped = HypothesisDeduplicationService().deduplicate([base, exact_dup, diff_bound])
    assert len(deduped) == 2

    # Review state transitions
    validator = HypothesisValidationService()
    validator.assert_valid_transition(HypothesisReviewStatus.GENERATED, HypothesisReviewStatus.APPROVED)
    with pytest.raises(InvalidReviewTransitionError):
        validator.assert_valid_transition(HypothesisReviewStatus.SUPERSEDED, HypothesisReviewStatus.APPROVED)

    # Refinement preserves version history
    rec = HypothesisRecord(
        hypothesis_id="hyp-1",
        title=base.title,
        statement=base.statement,
        category=base.category,
        domain="Materials Science",
        research_question="LLZO thermal stability",
        problem_description=base.problem_description,
        proposed_relationship=base.proposed_relationship,
        variables=base.variables,
        system_scope=base.system_scope,
        falsification_criteria=base.falsification_criteria,
        mechanistic_rationale=base.mechanistic_rationale,
        score_breakdown=HypothesisScoreBreakdown(
            evidence_support=50,
            scientific_plausibility=60,
            novelty_estimate=70,
            specificity_score=65,
            testability_score=70,
            falsifiability_score=45,
            gap_relevance_score=85,
            feasibility_estimate=70,
            contradiction_risk=0,
            overall_prioritization_score=62,
            formula_explanation="test",
        ),
        overall_score=62.0,
        evaluation_explanation="test",
    )
    refined = HypothesisRefinementService().refine(
        rec,
        RefineHypothesisRequest(
            statement="Conductivity decreases below 250 K due to grain-boundary freezing.",
            additional_falsification_criterion="EIS Nyquist semicircle remains unchanged at 250 K.",
        ),
        refined_by="dr.vance@genesis.edu",
    )
    assert refined.version == 2
    assert len(refined.version_history) == 2
    assert refined.version_history[0].statement == base.statement
