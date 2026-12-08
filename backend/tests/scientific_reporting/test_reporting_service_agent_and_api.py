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
from app.scientific_reporting.schemas.enums import (
    HumanReportReviewStatus,
    ReportCategory,
    ReportStatus,
)
from app.scientific_reporting.schemas.request import GenerateReportRequest
from app.scientific_reporting.services.report_service import ReportService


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
        paper_ids=["10.1000/ohmic"],
        system_scope="Ohmic DC resistor",
        mechanistic_rationale="Joule heating.",
        falsification_criteria=["Measured P scales linearly with I"],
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


async def test_reporting_service_and_agent_integration() -> None:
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

        report = await ReportService().generate_report(
            db,
            GenerateReportRequest(
                category=ReportCategory.INTEGRATED_RESEARCH,
                domain="physics",
                hypothesis_ids=[hyp_id],
                mathematical_analysis_ids=[sci_id],
                simulation_ids=["sim-missing"],  # partial report check
            ),
        )
        assert report.status == ReportStatus.GENERATED
        assert "scientific_simulation" in report.unavailable_modules
        assert len(report.sections) >= 3
        assert len(report.tables) >= 2

    registry = build_default_registry(mock_agent_mode=False)
    reg = registry.get("agt-rep-real-11")
    assert reg is not None and reg.instance is not None
    agent = reg.instance
    assert AgentCapability.REPORT_SYNTHESIS in agent.capabilities

    health = await agent.health_check()
    assert health.healthy is True and health.is_demo is False

    output = await agent.execute(
        AgentTaskInput(
            task_id=f"task-{uuid.uuid4().hex[:8]}",
            workflow_id=f"wf-{uuid.uuid4().hex[:8]}",
            research_id=f"res-{uuid.uuid4().hex[:8]}",
            task_name="Generate research report",
            description="Compile scientific report from hypothesis and math analysis.",
            research_question="How does current affect power?",
            domain="physics",
            parameters={
                "category": "INTEGRATED_RESEARCH",
                "hypothesis_ids": [hyp_id],
                "mathematical_analysis_ids": [sci_id],
                "research_id": None,
                "persist": True,
            },
        )
    )
    assert output.status == "completed"
    assert output.is_demo_output is False


@pytest.mark.asyncio
async def test_scientific_reporting_api_endpoints(client: AsyncClient) -> None:
    email_a = f"rep.a.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "StrongPassword123!",
            "fullName": "Dr. Curie",
            "institution": "GENESIS COE",
        },
    )
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['accessToken']}"}

    email_b = f"rep.b.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "StrongPassword123!",
            "fullName": "Dr. Bohr",
            "institution": "GENESIS COE",
        },
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['accessToken']}"}

    hyp_id = f"hyp-{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await HypothesisRepository().upsert_hypotheses(db, [_make_hypothesis(hyp_id)])

    # 1. Generate report
    gen_resp = await client.post(
        "/api/v1/reports/generate",
        headers=headers_a,
        json={
            "category": "HYPOTHESIS_DEVELOPMENT",
            "domain": "physics",
            "hypothesisIds": [hyp_id],
        },
    )
    assert gen_resp.status_code == 201
    report_id = gen_resp.json()["reportId"]

    # Cross-user isolation
    unauth = await client.get(f"/api/v1/reports/{report_id}", headers=headers_b)
    assert unauth.status_code == 404

    # List & Get
    list_resp = await client.get("/api/v1/reports", headers=headers_a)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1

    # Update draft section -> v2
    patch_resp = await client.patch(
        f"/api/v1/reports/{report_id}/sections/sec_abstract",
        headers=headers_a,
        json={
            "blocks": [
                {"blockId": "blk_1", "blockType": "PARAGRAPH", "text": "Updated abstract text."}
            ],
            "changeSummary": "Clarified abstract scope",
        },
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["version"] == 2

    # Validate
    val_resp = await client.post(f"/api/v1/reports/{report_id}/validate", headers=headers_a)
    assert val_resp.status_code == 200

    # Export PDF & Download
    exp_resp = await client.post(
        f"/api/v1/reports/{report_id}/export",
        headers=headers_a,
        json={"format": "pdf", "filenamePrefix": "../../evil_path"},
    )
    assert exp_resp.status_code == 201
    export_id = exp_resp.json()["exportId"]
    assert ".." not in exp_resp.json()["filename"]

    dl_resp = await client.get(
        f"/api/v1/reports/{report_id}/exports/{export_id}",
        headers=headers_a,
    )
    assert dl_resp.status_code == 200
    assert dl_resp.headers["content-type"] == "application/pdf"
    assert dl_resp.content.startswith(b"%PDF")

    # Cross-user download blocked
    dl_unauth = await client.get(
        f"/api/v1/reports/{report_id}/exports/{export_id}",
        headers=headers_b,
    )
    assert dl_unauth.status_code == 404

    # Versions & Compare & Review
    ver_resp = await client.get(f"/api/v1/reports/{report_id}/versions", headers=headers_a)
    assert ver_resp.status_code == 200
    assert ver_resp.json()["currentVersion"] == 2

    cmp_resp = await client.get(
        f"/api/v1/reports/{report_id}/versions/compare?version_a=1&version_b=2",
        headers=headers_a,
    )
    assert cmp_resp.status_code == 200
    assert len(cmp_resp.json()["differences"]) == 2

    rev_resp = await client.patch(
        f"/api/v1/reports/{report_id}/review",
        headers=headers_a,
        json={
            "status": HumanReportReviewStatus.APPROVED_FOR_EXPORT.value,
            "comments": "Formatting and citations verified.",
        },
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["humanReview"]["reviewerId"] == email_a
