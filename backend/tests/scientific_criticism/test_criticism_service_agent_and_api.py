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
from app.scientific_criticism.schemas.enums import (
    HumanReviewStatus,
    ReviewStatus,
    ReviewTargetType,
)
from app.scientific_criticism.schemas.request import CreateReviewRequest
from app.scientific_criticism.services.criticism_service import (
    ScientificCriticismService,
)


def _make_hypothesis(hyp_id: str) -> HypothesisRecord:
    return HypothesisRecord(
        hypothesis_id=hyp_id,
        title="Doping lowers activation barrier in solid electrolyte",
        statement="Aliovalent doping reduces lithium migration barrier.",
        category=HypothesisCategory.MECHANISTIC,
        domain="materials_science",
        research_question="How does doping affect migration barrier?",
        problem_description="Understand ion transport.",
        proposed_relationship="Barrier decreases with optimal dopant concentration.",
        system_scope="Garnet oxide electrolyte",
        mechanistic_rationale="Widens bottleneck windows.",
        assumptions=["Single-phase cubic garnet"],
        falsification_criteria=["Measured Ea increases across all dopant levels"],
        score_breakdown=HypothesisScoreBreakdown(
            evidence_support=70.0,
            scientific_plausibility=85.0,
            novelty_estimate=60.0,
            specificity_score=80.0,
            testability_score=85.0,
            falsifiability_score=80.0,
            gap_relevance_score=70.0,
            feasibility_estimate=75.0,
            contradiction_risk=15.0,
            overall_prioritization_score=76.0,
            formula_explanation="Score",
        ),
        overall_score=76.0,
        evaluation_explanation="Testable hypothesis.",
    )


async def test_service_and_agent_with_module07_and_partial_failure() -> None:
    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    hyp_repo = HypothesisRepository()
    async with AsyncSessionLocal() as db:
        await hyp_repo.upsert_hypotheses(db, [_make_hypothesis(hyp_id)])

        svc = ScientificCriticismService()
        rec = svc.create_review_record(
            CreateReviewRequest(
                target_type=ReviewTargetType.HYPOTHESIS,
                target_id=hyp_id,
                mathematical_analysis_ids=["sci-missing-id"],  # secondary missing -> warning
                domain="materials_science",
            )
        )
        executed = await svc.execute_review(db, rec)
        assert executed.status == ReviewStatus.COMPLETED
        assert any("sci-missing-id" in w for w in executed.warnings)
        assert executed.final_assessment is not None
        assert "validation_handoff" in executed.downstream.model_dump()

    registry = build_default_registry(mock_agent_mode=False)
    reg = registry.get("agt-crit-real-09")
    assert reg is not None and reg.instance is not None
    agent = reg.instance
    assert AgentCapability.SCIENTIFIC_CRITIQUE in agent.capabilities

    health = await agent.health_check()
    assert health.healthy is True and health.is_demo is False

    output = await agent.execute(
        AgentTaskInput(
            task_id=f"task-{uuid.uuid4().hex[:8]}",
            workflow_id=f"wf-{uuid.uuid4().hex[:8]}",
            research_id=f"res-{uuid.uuid4().hex[:8]}",
            task_name="Critique hypothesis",
            description="Run scientific criticism on hypothesis.",
            research_question="How does doping affect migration barrier?",
            domain="materials_science",
            parameters={
                "target_type": "HYPOTHESIS",
                "target_id": hyp_id,
                "research_id": None,
                "persist": True,
            },
        )
    )
    assert output.status == "completed"
    assert output.is_demo_output is False
    assert output.structured_data["target_id"] == hyp_id


@pytest.mark.asyncio
async def test_scientific_criticism_api_endpoints(client: AsyncClient) -> None:
    email_a = f"critic.a.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "StrongPassword123!",
            "fullName": "Dr. Popper",
            "institution": "GENESIS COE",
        },
    )
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['accessToken']}"}

    email_b = f"critic.b.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "StrongPassword123!",
            "fullName": "Dr. Kuhn",
            "institution": "GENESIS COE",
        },
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['accessToken']}"}

    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await HypothesisRepository().upsert_hypotheses(db, [_make_hypothesis(hyp_id)])

    # 1. Create & run review
    create_resp = await client.post(
        "/api/v1/scientific-reviews",
        headers=headers_a,
        json={
            "targetType": "HYPOTHESIS",
            "targetId": hyp_id,
            "domain": "materials_science",
            "maxDebateRounds": 2,
            "autoRun": False,
        },
    )
    assert create_resp.status_code == 201
    review_id = create_resp.json()["reviewId"]

    # Assessment before run -> 409
    pre_assess = await client.get(
        f"/api/v1/scientific-reviews/{review_id}/assessment", headers=headers_a
    )
    assert pre_assess.status_code == 409

    # Run review
    run_resp = await client.post(
        f"/api/v1/scientific-reviews/{review_id}/run", headers=headers_a
    )
    assert run_resp.status_code == 200
    assert run_resp.json()["status"] == "COMPLETED"
    criticisms = run_resp.json()["criticisms"]
    assert len(criticisms) >= 1
    crit_id = criticisms[0]["criticismId"]

    # Tenant isolation: user B cannot access user A's review
    unauth = await client.get(f"/api/v1/scientific-reviews/{review_id}", headers=headers_b)
    assert unauth.status_code == 404

    # List, Get, Criticisms filter, Debate, Assessment
    list_resp = await client.get("/api/v1/scientific-reviews", headers=headers_a)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1

    crits_resp = await client.get(
        f"/api/v1/scientific-reviews/{review_id}/criticisms?severity=MAJOR",
        headers=headers_a,
    )
    assert crits_resp.status_code == 200

    debate_resp = await client.get(
        f"/api/v1/scientific-reviews/{review_id}/debate", headers=headers_a
    )
    assert debate_resp.status_code == 200
    assert len(debate_resp.json()["rounds"]) >= 1

    assess_resp = await client.get(
        f"/api/v1/scientific-reviews/{review_id}/assessment", headers=headers_a
    )
    assert assess_resp.status_code == 200

    # Add rebuttal
    reb_resp = await client.post(
        f"/api/v1/scientific-reviews/{review_id}/criticisms/{crit_id}/rebuttals",
        headers=headers_a,
        json={
            "responseSummary": f"Attached literature DOI for {hyp_id}.",
            "addressedPoints": ["Linked primary paper"],
            "evidenceRefs": [
                {
                    "sourceType": "paper",
                    "sourceId": "10.1000/example",
                    "supportType": "DIRECT_SUPPORT",
                    "relationshipNote": "Supports migration barrier claim",
                }
            ],
        },
    )
    assert reb_resp.status_code == 201
    assert reb_resp.json()["outcome"] == "FULLY_RESOLVE"

    # Human review (identity derived from authenticated user)
    hum_resp = await client.patch(
        f"/api/v1/scientific-reviews/{review_id}/human-review",
        headers=headers_a,
        json={
            "status": HumanReviewStatus.APPROVED_FOR_NEXT_STAGE.value,
            "comments": "Verified rebuttal and ready for Module 12 validation.",
        },
    )
    assert hum_resp.status_code == 200
    assert hum_resp.json()["humanReview"]["reviewerId"] == email_a

    # Reassess -> version 2
    reassess_resp = await client.post(
        f"/api/v1/scientific-reviews/{review_id}/reassess",
        headers=headers_a,
        json={"reason": "Verify after evidence update"},
    )
    assert reassess_resp.status_code == 200
    assert reassess_resp.json()["version"] == 2
