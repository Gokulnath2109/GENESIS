from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.db.session import AsyncSessionLocal
from app.experiment_design.generators import STUDY_GENERATORS
from app.experiment_design.schemas.experiment import StudyCategory
from app.experiment_design.schemas.factors import FactorDefinition
from app.experiment_design.schemas.request import (
    DesignExperimentRequest,
    SampleSizeAssumptionsInput,
)
from app.experiment_design.schemas.safety import SafetyReviewStatus
from app.experiment_design.schemas.variables import (
    ExperimentalVariable,
    ExperimentalVariableRole,
)
from app.experiment_design.services.experiment_design_service import (
    ExperimentDesignService,
)
from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisRecord,
    HypothesisScoreBreakdown,
    HypothesisVariable,
)


def _make_hypothesis(hyp_id: str) -> HypothesisRecord:
    return HypothesisRecord(
        hypothesis_id=hyp_id,
        title="Temperature increases ionic conductivity of solid electrolyte",
        statement="Increasing temperature increases ionic conductivity according to Arrhenius behavior.",
        category=HypothesisCategory.CAUSAL,
        domain="materials_science",
        research_question="How does temperature affect ionic conductivity?",
        problem_description="Measure temperature dependence of conductivity.",
        proposed_relationship="sigma ~ exp(-Ea / (k_B * T))",
        variables=[
            HypothesisVariable(name="temperature", role="independent", unit="K"),
            HypothesisVariable(name="conductivity", role="dependent", unit="S/cm"),
        ],
        system_scope="Solid-state Li-ion pellet",
        boundary_conditions=["T in [298, 373] K"],
        mechanistic_rationale="Thermally activated ion hopping.",
        assumptions=["No phase transition in tested temperature range"],
        falsification_criteria=["Conductivity decreases or remains flat across T"],
        score_breakdown=HypothesisScoreBreakdown(
            evidence_support=82.0,
            scientific_plausibility=88.0,
            novelty_estimate=60.0,
            specificity_score=85.0,
            testability_score=90.0,
            falsifiability_score=88.0,
            gap_relevance_score=75.0,
            feasibility_estimate=85.0,
            contradiction_risk=15.0,
            overall_prioritization_score=80.0,
            formula_explanation="Deterministic score",
        ),
        overall_score=80.0,
        evaluation_explanation="Strong physical testability.",
    )


def test_all_eight_study_generators() -> None:
    req = DesignExperimentRequest(
        research_question="Evaluate temperature and pressure effects on conductivity",
        domain="materials_science",
        factors=[
            FactorDefinition(factor_id="f1", name="temperature", symbol="T", levels=[300, 350], unit="K"),
            FactorDefinition(factor_id="f2", name="pressure", symbol="P", levels=[1.0, 2.0], unit="MPa"),
        ],
        sample_size_assumptions=SampleSizeAssumptionsInput(
            analysis_type="two_sample_mean",
            desired_power=0.80,
            alpha=0.05,
            effect_size=0.6,
        ),
        significance_threshold=0.05,
    )
    variables = [
        ExperimentalVariable(
            variable_id="v1",
            name="temperature",
            symbol="T",
            role=ExperimentalVariableRole.INDEPENDENT,
            unit="K",
            is_manipulable=True,
        ),
        ExperimentalVariable(
            variable_id="v2",
            name="conductivity",
            symbol="sigma",
            role=ExperimentalVariableRole.DEPENDENT,
            unit="S/cm",
        ),
    ]

    for category, generator in STUDY_GENERATORS.items():
        rec = generator.generate(
            request=req,
            hypothesis=None,
            math_analyses=[],
            variables=variables,
            non_manipulable_factors=[],
            mapping_warnings=[],
        )
        assert rec.category == category
        assert rec.execution_status == "PROPOSED_NOT_EXECUTED"
        assert "design_id" in rec.downstream.simulation_spec
        assert "confounders_and_biases" in rec.downstream.critique_context
        assert rec.downstream.validation_spec["execution_status"] == "PROPOSED_NOT_EXECUTED"


async def test_service_and_agent_with_module07_hypothesis() -> None:
    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    hyp_repo = HypothesisRepository()
    async with AsyncSessionLocal() as db:
        await hyp_repo.upsert_hypotheses(db, [_make_hypothesis(hyp_id)])

        service = ExperimentDesignService(hypothesis_repo=hyp_repo)
        resp = await service.generate_designs(
            DesignExperimentRequest(
                hypothesis_id=hyp_id,
                preferred_categories=[
                    StudyCategory.CONTROLLED_EXPERIMENT,
                    StudyCategory.COMPUTATIONAL_EXPERIMENT,
                ],
                max_candidates=2,
            ),
            db=db,
        )
        assert resp.total_candidates == 2
        assert all(d.hypothesis_id == hyp_id for d in resp.designs)

    registry = build_default_registry(mock_agent_mode=False)
    reg = registry.get("agt-exp-real-07")
    assert reg is not None and reg.instance is not None
    agent = reg.instance
    assert AgentCapability.EXPERIMENT_DESIGN in agent.capabilities

    health = await agent.health_check()
    assert health.healthy is True and health.is_demo is False

    output = await agent.execute(
        AgentTaskInput(
            task_id=f"task-{uuid.uuid4().hex[:8]}",
            workflow_id=f"wf-{uuid.uuid4().hex[:8]}",
            research_id=f"res-{uuid.uuid4().hex[:8]}",
            task_name="Design conductivity experiment",
            description="Generate experiment designs for hypothesis.",
            research_question="How does temperature affect conductivity?",
            domain="materials_science",
            parameters={"hypothesis_id": hyp_id, "research_id": None, "persist": True},
        )
    )
    assert output.status == "completed"
    assert output.is_demo_output is False
    assert output.structured_data["total_candidates"] >= 1


@pytest.mark.asyncio
async def test_experiment_design_api_endpoints(client: AsyncClient) -> None:
    email = f"designer.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "fullName": "Dr. Fisher",
            "institution": "GENESIS COE",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Design experiments
    design_resp = await client.post(
        "/api/v1/experiments/design",
        headers=headers,
        json={
            "researchQuestion": "Does catalyst loading increase reaction yield?",
            "domain": "chemistry",
            "preferredCategories": ["CONTROLLED_EXPERIMENT", "FACTORIAL_DESIGN"],
            "maxCandidates": 2,
            "variables": [
                {
                    "variableId": "v1",
                    "name": "catalyst_loading",
                    "role": "INDEPENDENT",
                    "unit": "mol%",
                    "isManipulable": True,
                },
                {
                    "variableId": "v2",
                    "name": "reaction_yield",
                    "role": "DEPENDENT",
                    "unit": "%",
                },
            ],
            "factors": [
                {"factorId": "f1", "name": "catalyst_loading", "levels": [1.0, 5.0], "unit": "mol%"},
                {"factorId": "f2", "name": "temperature", "levels": [300, 350], "unit": "K"},
            ],
            "sampleSizeAssumptions": {
                "analysisType": "two_sample_mean",
                "desiredPower": 0.80,
                "alpha": 0.05,
                "effectSize": 0.8,
            },
            "significanceThreshold": 0.05,
        },
    )
    assert design_resp.status_code == 201
    designs = design_resp.json()["designs"]
    assert len(designs) == 2
    d1_id = designs[0]["designId"]
    d2_id = designs[1]["designId"]

    # 2. List & Get
    list_resp = await client.get("/api/v1/experiments", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 2

    get_resp = await client.get(f"/api/v1/experiments/{d1_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["executionStatus"] == "PROPOSED_NOT_EXECUTED"

    # 3. Compare
    cmp_resp = await client.post(
        "/api/v1/experiments/compare",
        headers=headers,
        json={"designIds": [d1_id, d2_id]},
    )
    assert cmp_resp.status_code == 200
    assert cmp_resp.json()["recommendedDesignId"] in (d1_id, d2_id)

    # 4. Refine
    refine_resp = await client.post(
        f"/api/v1/experiments/{d1_id}/refine",
        headers=headers,
        json={"changeSummary": "Updated significance threshold and added ambient humidity control"},
    )
    assert refine_resp.status_code == 200
    assert refine_resp.json()["version"] == 2
    assert len(refine_resp.json()["versionHistory"]) == 1

    # 5. Review (403 without credentials, 200 with credentials)
    bad_rev = await client.patch(
        f"/api/v1/experiments/{d1_id}/review",
        headers=headers,
        json={"safetyStatus": SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER.value},
    )
    assert bad_rev.status_code == 403

    good_rev = await client.patch(
        f"/api/v1/experiments/{d1_id}/review",
        headers=headers,
        json={
            "safetyStatus": SafetyReviewStatus.APPROVED_BY_AUTHORIZED_REVIEWER.value,
            "reviewerCredentials": "EHS-Officer-2026",
            "reviewNotes": "Fume hood containment verified.",
        },
    )
    assert good_rev.status_code == 200
    assert good_rev.json()["safetyReview"]["safetyStatus"] == "APPROVED_BY_AUTHORIZED_REVIEWER"

    # 6. Hypothesis experiments endpoint
    hyp_exps = await client.get("/api/v1/hypotheses/hyp-none/experiments", headers=headers)
    assert hyp_exps.status_code == 200
