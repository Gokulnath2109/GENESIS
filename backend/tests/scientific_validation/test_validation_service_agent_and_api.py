from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.db.session import AsyncSessionLocal
from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisRecord,
    HypothesisScoreBreakdown,
)
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas.analysis import AnalysisStatus, ScientificAnalysisRecord
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.variable import ScientificVariable
from app.scientific_validation.schemas.enums import (
    HumanValidationStatus,
    OverallRecommendation,
    ValidationRunStatus,
    ValidationTargetType,
)
from app.scientific_validation.schemas.request import CreateValidationRequest
from app.scientific_validation.services.validation_service import (
    ScientificValidationService,
)


def _make_hypothesis(hyp_id: str) -> HypothesisRecord:
    return HypothesisRecord(
        hypothesis_id=hyp_id,
        title="Ohmic heating scales quadratically with current",
        statement="Resistive power P = I^2 * R.",
        category=HypothesisCategory.CAUSAL,
        domain="physics",
        research_question="How does current affect resistive power?",
        problem_description="Quantify Joule heating.",
        proposed_relationship="P = I^2 * R",
        paper_ids=["arxiv:2401.00001"],
        system_scope="Ohmic DC resistor",
        mechanistic_rationale="Joule heating.",
        falsification_criteria=["Measured P scales linearly rather than quadratically with I"],
        score_breakdown=HypothesisScoreBreakdown(
            evidence_support=80.0,
            scientific_plausibility=90.0,
            novelty_estimate=40.0,
            specificity_score=85.0,
            testability_score=95.0,
            falsifiability_score=90.0,
            gap_relevance_score=70.0,
            feasibility_estimate=95.0,
            contradiction_risk=10.0,
            overall_prioritization_score=78.0,
            formula_explanation="Score",
        ),
        overall_score=78.0,
        evaluation_explanation="Strong physical testability.",
    )


async def test_service_and_agent_with_modules_07_08() -> None:
    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    sci_id = f"sci-{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await HypothesisRepository().upsert_hypotheses(db, [_make_hypothesis(hyp_id)])
        await AnalysisRepository().save_analysis(
            db,
            ScientificAnalysisRecord(
                analysis_id=sci_id,
                hypothesis_id=hyp_id,
                status=AnalysisStatus.ANALYSIS_COMPLETED,
                equations=[ScientificEquation(name="Joule", expression="P = I**2 * R")],
                variables=[
                    ScientificVariable(symbol="P", name="Power", unit="W"),
                    ScientificVariable(symbol="I", name="Current", unit="A", value=3.0),
                    ScientificVariable(symbol="R", name="Resistance", unit="ohm", value=4.0),
                ],
                numerical_results={"P": 36.0},
                explanation="Verified",
            ),
        )

        svc = ScientificValidationService()
        run = svc.create_run_record(
            CreateValidationRequest(
                target_type=ValidationTargetType.HYPOTHESIS,
                target_id=hyp_id,
                mathematical_analysis_ids=[sci_id],
            )
        )
        executed = await svc.execute_run(db, run)
        assert executed.status == ValidationRunStatus.COMPLETED
        assert executed.assessment is not None
        assert executed.assessment.overall_recommendation == OverallRecommendation.VALIDATION_PASSED_WITHIN_SCOPE

    registry = build_default_registry(mock_agent_mode=False)
    reg = registry.get("agt-val-real-10")
    assert reg is not None and reg.instance is not None
    agent = reg.instance
    assert AgentCapability.EVIDENCE_VALIDATION in agent.capabilities

    health = await agent.health_check()
    assert health.healthy is True and health.is_demo is False

    output = await agent.execute(
        AgentTaskInput(
            task_id=f"task-{uuid.uuid4().hex[:8]}",
            workflow_id=f"wf-{uuid.uuid4().hex[:8]}",
            research_id=f"res-{uuid.uuid4().hex[:8]}",
            task_name="Validate hypothesis and math",
            description="Run Module 12 validation.",
            research_question="How does current affect power?",
            domain="physics",
            parameters={
                "target_type": "HYPOTHESIS",
                "target_id": hyp_id,
                "mathematical_analysis_ids": [sci_id],
                "research_id": None,
                "persist": True,
            },
        )
    )
    assert output.status == "completed"
    assert output.is_demo_output is False


@pytest.mark.asyncio
async def test_scientific_validation_api_endpoints(client: AsyncClient) -> None:
    email_a = f"val.a.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "StrongPassword123!",
            "fullName": "Dr. Gauss",
            "institution": "GENESIS COE",
        },
    )
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['accessToken']}"}

    email_b = f"val.b.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "StrongPassword123!",
            "fullName": "Dr. Laplace",
            "institution": "GENESIS COE",
        },
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['accessToken']}"}

    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await HypothesisRepository().upsert_hypotheses(db, [_make_hypothesis(hyp_id)])

    # 1. Create & run validation
    create_resp = await client.post(
        "/api/v1/validations",
        headers=headers_a,
        json={
            "targetType": "HYPOTHESIS",
            "targetId": hyp_id,
            "autoRun": False,
        },
    )
    assert create_resp.status_code == 201
    val_id = create_resp.json()["validationId"]

    run_resp = await client.post(f"/api/v1/validations/{val_id}/run", headers=headers_a)
    assert run_resp.status_code == 200
    assert run_resp.json()["status"] == "COMPLETED"

    # Cross-user isolation
    unauth = await client.get(f"/api/v1/validations/{val_id}", headers=headers_b)
    assert unauth.status_code == 404

    # List, Get, Results filter, Status
    list_resp = await client.get("/api/v1/validations", headers=headers_a)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1

    res_resp = await client.get(f"/api/v1/validations/{val_id}/results?status=PASS", headers=headers_a)
    assert res_resp.status_code == 200
    assert res_resp.json()["total"] >= 1

    status_resp = await client.get(f"/api/v1/validations/{val_id}/status", headers=headers_a)
    assert status_resp.status_code == 200
    assert status_resp.json()["overallRecommendation"] == "VALIDATION_PASSED_WITHIN_SCOPE"

    # Human review
    hum_resp = await client.patch(
        f"/api/v1/validations/{val_id}/review",
        headers=headers_a,
        json={
            "status": HumanValidationStatus.APPROVED_WITHIN_SCOPE.value,
            "comments": "Verified within ohmic regime.",
        },
    )
    assert hum_resp.status_code == 200
    assert hum_resp.json()["humanReview"]["reviewerId"] == email_a

    # Revalidate -> v2, v1 marked SUPERSEDED
    reval_resp = await client.post(
        f"/api/v1/validations/{val_id}/revalidate",
        headers=headers_a,
        json={"reason": "Revalidate with updated scope"},
    )
    assert reval_resp.status_code == 201
    val2_id = reval_resp.json()["validationId"]
    assert reval_resp.json()["version"] == 2
    assert reval_resp.json()["previousValidationId"] == val_id

    v1_after = await client.get(f"/api/v1/validations/{val_id}", headers=headers_a)
    assert v1_after.json()["status"] == "SUPERSEDED"
    assert v1_after.json()["supersededBy"] == val2_id

    # Compare & Target History
    cmp_resp = await client.post(
        "/api/v1/validations/compare",
        headers=headers_a,
        json={"validationIds": [val_id, val2_id]},
    )
    assert cmp_resp.status_code == 200
    assert len(cmp_resp.json()["entries"]) == 2

    hist_resp = await client.get(
        f"/api/v1/validation-targets/HYPOTHESIS/{hyp_id}/history",
        headers=headers_a,
    )
    assert hist_resp.status_code == 200
    assert hist_resp.json()["total"] >= 2
