from __future__ import annotations

import math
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
    HypothesisVariable,
)
from app.scientific_reasoning.schemas.analysis import AnalysisStatus
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.request import AnalyzeHypothesisRequest
from app.scientific_reasoning.schemas.variable import ScientificVariable
from app.scientific_reasoning.services.hypothesis_reasoning_service import (
    HypothesisReasoningService,
)


def _sample_hypothesis(hypothesis_id: str) -> HypothesisRecord:
    return HypothesisRecord(
        hypothesis_id=hypothesis_id,
        title="Ohmic heating increases power quadratically with current",
        statement="Increasing electrical current increases resistive power dissipation quadratically.",
        category=HypothesisCategory.CAUSAL,
        domain="physics",
        research_question="How does current affect resistive heating?",
        problem_description="Quantify resistive power dissipation.",
        proposed_relationship="P = I^2 * R",
        variables=[
            HypothesisVariable(name="I", role="independent", unit="A"),
            HypothesisVariable(name="R", role="control", unit="ohm"),
        ],
        system_scope="Ohmic DC resistor",
        boundary_conditions=["Constant resistance R"],
        mechanistic_rationale="Joule heating scales with current squared.",
        assumptions=["Temperature coefficient of resistance is negligible"],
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
            formula_explanation="Deterministic weighted score.",
        ),
        overall_score=78.0,
        evaluation_explanation="Strong physical testability.",
    )


async def test_service_missing_equations_and_partial_parameters() -> None:
    service = HypothesisReasoningService()

    no_eq = await service.analyze_hypothesis(AnalyzeHypothesisRequest())
    assert no_eq.status == AnalysisStatus.INSUFFICIENT_PARAMETERS
    assert "equations" in no_eq.missing_parameters

    partial = await service.analyze_hypothesis(
        AnalyzeHypothesisRequest(
            equations=[ScientificEquation(name="Joule", expression="P = I**2 * R")],
            variables=[
                ScientificVariable(symbol="I", name="Current", unit="A", value=2.0),
                ScientificVariable(symbol="R", name="Resistance", unit="ohm"),
            ],
        )
    )
    assert partial.status == AnalysisStatus.PARTIALLY_ANALYZED
    assert "R" in partial.missing_parameters


async def test_service_with_module07_hypothesis_and_inconsistency() -> None:
    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    repo = HypothesisRepository()
    async with AsyncSessionLocal() as db:
        await repo.upsert_hypotheses(db, [_sample_hypothesis(hyp_id)])

        service = HypothesisReasoningService(hypothesis_repo=repo)
        res = await service.analyze_hypothesis(
            AnalyzeHypothesisRequest(
                hypothesis_id=hyp_id,
                equations=[ScientificEquation(name="Joule", expression="P = I**2 * R")],
                variables=[
                    ScientificVariable(symbol="P", name="Power", unit="W"),
                    ScientificVariable(symbol="I", name="Current", unit="A", value=3.0, uncertainty=0.1),
                    ScientificVariable(symbol="R", name="Resistance", unit="ohm", value=10.0, uncertainty=0.5),
                ],
                solve_for="I",
            ),
            db=db,
        )
        assert res.status == AnalysisStatus.ANALYSIS_COMPLETED
        assert math.isclose(res.numerical_results["P"], 90.0)
        assert res.uncertainty_results is not None
        assert res.sensitivity_results is not None
        assert res.sensitivity_results.dominant_parameter == "I"
        assert "solved_for_I" in res.symbolic_results

        bad = await service.analyze_hypothesis(
            AnalyzeHypothesisRequest(
                equations=[ScientificEquation(name="BadUnits", expression="P = I + R")],
                variables=[
                    ScientificVariable(symbol="P", name="Power", unit="W"),
                    ScientificVariable(symbol="I", name="Current", unit="A", value=3.0),
                    ScientificVariable(symbol="R", name="Resistance", unit="ohm", value=10.0),
                ],
            ),
            db=db,
        )
        assert bad.status == AnalysisStatus.MATHEMATICAL_INCONSISTENCY


async def test_scientific_reasoning_agent_registration_and_execution() -> None:
    registry = build_default_registry(mock_agent_mode=False)
    reg = registry.get("agt-math-real-06")
    assert reg is not None and reg.instance is not None
    agent = reg.instance
    assert AgentCapability.MATHEMATICAL_REASONING in agent.capabilities

    health = await agent.health_check()
    assert health.healthy is True
    assert health.is_demo is False

    output = await agent.execute(
        AgentTaskInput(
            task_id=f"task-{uuid.uuid4().hex[:8]}",
            workflow_id=f"wf-{uuid.uuid4().hex[:8]}",
            research_id=f"res-{uuid.uuid4().hex[:8]}",
            task_name="Evaluate kinetic energy",
            description="Compute kinetic energy for mass and velocity.",
            research_question="Evaluate kinetic energy",
            domain="physics",
            parameters={
                "research_id": None,
                "equations": [{"name": "KineticEnergy", "expression": "E = 0.5 * m * v**2"}],
                "variables": [
                    {"symbol": "E", "name": "Energy", "unit": "J"},
                    {"symbol": "m", "name": "Mass", "unit": "kg", "value": 2.0},
                    {"symbol": "v", "name": "Velocity", "unit": "m/s", "value": 3.0},
                ],
                "persist": True,
            },
        )
    )
    assert output.status == "completed"
    assert output.is_demo_output is False
    assert math.isclose(output.structured_data["numerical_results"]["E"], 9.0)


@pytest.mark.asyncio
async def test_scientific_reasoning_api_endpoints(client: AsyncClient) -> None:
    email = f"reasoner.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "fullName": "Dr. Euler",
            "institution": "GENESIS COE",
        },
    )
    assert reg.status_code in (200, 201)
    token = reg.json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Analyze
    analyze_resp = await client.post(
        "/api/v1/scientific-reasoning/analyze",
        headers=headers,
        json={
            "equations": [{"name": "OhmsLaw", "expression": "V = I * R"}],
            "variables": [
                {"symbol": "V", "name": "Voltage", "unit": "V"},
                {"symbol": "I", "name": "Current", "unit": "A", "value": 2.5, "uncertainty": 0.05},
                {"symbol": "R", "name": "Resistance", "unit": "ohm", "value": 4.0, "uncertainty": 0.1},
            ],
        },
    )
    assert analyze_resp.status_code == 201
    analysis_id = analyze_resp.json()["analysisId"]
    assert analyze_resp.json()["status"] == "ANALYSIS_COMPLETED"

    # 2. List analyses
    list_resp = await client.get("/api/v1/scientific-reasoning/analyses", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1

    # 3. Get analysis + 404
    get_resp = await client.get(f"/api/v1/scientific-reasoning/analyses/{analysis_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["analysisId"] == analysis_id

    missing_resp = await client.get("/api/v1/scientific-reasoning/analyses/sci_missing", headers=headers)
    assert missing_resp.status_code == 404

    # 4. Evaluate equation (symbolic + unsafe rejection)
    eval_resp = await client.post(
        "/api/v1/scientific-reasoning/equations/evaluate",
        headers=headers,
        json={"expression": "x**2 + 2*x + 1", "operation": "factor"},
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()["result"] == "(x + 1)**2"

    unsafe_resp = await client.post(
        "/api/v1/scientific-reasoning/equations/evaluate",
        headers=headers,
        json={"expression": "__import__('os').system('ls')", "operation": "simplify"},
    )
    assert unsafe_resp.status_code == 422

    # 5. Dimensional analysis
    dim_resp = await client.post(
        "/api/v1/scientific-reasoning/dimensional-analysis",
        headers=headers,
        json={"expression": "F = m * a", "variableUnits": {"F": "N", "m": "kg", "a": "m/s^2"}},
    )
    assert dim_resp.status_code == 200
    assert dim_resp.json()["status"] == "CONSISTENT"

    # 6. Sensitivity
    sens_resp = await client.post(
        "/api/v1/scientific-reasoning/sensitivity",
        headers=headers,
        json={"expression": "I**2 * R", "nominalValues": {"I": 2.0, "R": 5.0}},
    )
    assert sens_resp.status_code == 200
    assert sens_resp.json()["dominantParameter"] == "I"

    # 7. Statistics
    stat_resp = await client.post(
        "/api/v1/scientific-reasoning/statistics",
        headers=headers,
        json={"method": "pearson", "x": [1.0, 2.0, 3.0, 4.0], "y": [2.0, 4.0, 6.0, 8.0]},
    )
    assert stat_resp.status_code == 200
    assert math.isclose(stat_resp.json()["effectSize"], 1.0, abs_tol=1e-9)
