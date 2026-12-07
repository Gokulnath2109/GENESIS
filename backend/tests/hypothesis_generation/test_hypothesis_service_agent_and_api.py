import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.db.session import AsyncSessionLocal
from app.document_intelligence.api.endpoints import get_doc_service
from app.document_intelligence.intake.storage import LocalDocumentStorage
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
)
from app.hypothesis_generation.agent import (
    HypothesisGenerationAgent,
    register_hypothesis_agent,
)
from app.hypothesis_generation.api.routes import get_hypothesis_service
from app.hypothesis_generation.schemas import (
    GenerateHypothesesRequest,
    HypothesisReviewStatus,
)
from app.hypothesis_generation.services.hypothesis_generation_service import (
    HypothesisGenerationService,
)
from app.knowledge_graph.api.endpoints import get_kg_doc_service, get_kg_store
from app.knowledge_graph.exceptions import GraphBackendUnavailableError
from app.knowledge_graph.storage.memory_store import InMemoryGraphStore
from app.main import create_app
from app.research_gaps.api.routes import get_gap_service
from app.research_gaps.services.gap_discovery_service import GapDiscoveryService
from tests.document_intelligence.pdf_fixtures import build_synthetic_scientific_pdf


class UnavailableGraphStore(InMemoryGraphStore):
    async def get_subgraph(self, **kwargs):
        raise GraphBackendUnavailableError("Simulated Neo4j outage")


@pytest.mark.asyncio
async def test_hypothesis_partial_failure_when_graph_unavailable():
    service = HypothesisGenerationService(graph_store=UnavailableGraphStore())
    async with AsyncSessionLocal() as db:
        res = await service.generate(
            db,
            GenerateHypothesesRequest(
                research_question="How does Ta doping alter LLZO conductivity?",
                domain="Materials Science",
            ),
            persist=False,
        )
    assert any("Knowledge graph unavailable" in w for w in res.warnings)


@pytest.mark.asyncio
async def test_hypothesis_api_and_agent_end_to_end(tmp_path: Path):
    app = create_app()
    storage = LocalDocumentStorage(base_dir=tmp_path)
    doc_service = DocumentIntelligenceService(storage=storage)
    kg_store = InMemoryGraphStore()
    gap_service = GapDiscoveryService(document_service=doc_service, graph_store=kg_store)
    hyp_service = HypothesisGenerationService(graph_store=kg_store)

    app.dependency_overrides[get_doc_service] = lambda: doc_service
    app.dependency_overrides[get_kg_store] = lambda: kg_store
    app.dependency_overrides[get_kg_doc_service] = lambda: doc_service
    app.dependency_overrides[get_gap_service] = lambda: gap_service
    app.dependency_overrides[get_hypothesis_service] = lambda: hyp_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "fullName": "Dr. Hyp Tester",
                "email": f"hyp.{uuid.uuid4().hex[:8]}@genesis.edu",
                "password": "StrongPassword1",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['accessToken']}"}

        # Upload & process synthetic PDF -> KG -> Module 06 Gaps
        up = await ac.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("llzo_hyp.pdf", build_synthetic_scientific_pdf(), "application/pdf")},
        )
        doc_id = up.json()["id"]
        async with AsyncSessionLocal() as db:
            await doc_service.process_document(db, doc_id)

        await ac.post(f"/api/v1/knowledge/ingest/documents/{doc_id}", headers=headers)
        gap_res = await ac.post(
            "/api/v1/research-gaps/discover",
            headers=headers,
            json={
                "researchQuestion": "What limits large-scale LLZO solid-state electrolyte assembly?",
                "domain": "Materials Science",
                "keywords": ["LLZO", "DFT"],
                "documentIds": [doc_id],
            },
        )
        gap_ids = [g["gapId"] for g in gap_res.json()["gaps"]]
        assert len(gap_ids) >= 1

        # Generate hypotheses from Module 06 gaps
        gen_res = await ac.post(
            "/api/v1/hypotheses/generate",
            headers=headers,
            json={
                "researchQuestion": "How can Ta-doped LLZO air stability and conductivity be improved?",
                "domain": "Materials Science",
                "gapIds": gap_ids,
            },
        )
        assert gen_res.status_code == 200
        gen_body = gen_res.json()
        assert gen_body["totalCandidates"] >= 1
        hyp_id = gen_body["hypotheses"][0]["hypothesisId"]

        # List, get by ID, get by gap ID
        lst = await ac.get("/api/v1/hypotheses", headers=headers)
        assert lst.status_code == 200
        assert lst.json()["total"] >= 1

        detail = await ac.get(f"/api/v1/hypotheses/{hyp_id}", headers=headers)
        assert detail.status_code == 200

        by_gap = await ac.get(f"/api/v1/research-gaps/{gap_ids[0]}/hypotheses", headers=headers)
        assert by_gap.status_code == 200

        # Review transition -> APPROVED
        rev = await ac.patch(
            f"/api/v1/hypotheses/{hyp_id}/review",
            headers=headers,
            json={"status": HypothesisReviewStatus.APPROVED.value, "notes": "Well-structured"},
        )
        assert rev.status_code == 200
        assert rev.json()["reviewStatus"] == "APPROVED"

        # Refine -> version 2 preserving version history
        ref = await ac.post(
            f"/api/v1/hypotheses/{hyp_id}/refine",
            headers=headers,
            json={
                "clarifyScope": "Dry-room (<1% RH) assembly conditions",
                "refinementReason": "Clarify environmental boundary",
            },
        )
        assert ref.status_code == 200
        assert ref.json()["version"] == 2
        assert len(ref.json()["versionHistory"]) == 2

        # Agent registration & execution
        registry = build_default_registry(mock_agent_mode=True)
        register_hypothesis_agent(registry, service=hyp_service)
        selected = registry.select_agent_for_capability(
            AgentCapability.HYPOTHESIS_GENERATION, allow_demo=True
        )
        assert isinstance(selected.instance, HypothesisGenerationAgent)
        out = await selected.instance.execute(
            AgentTaskInput(
                workflow_id="wf-hyp-1",
                research_id="res-hyp-1",
                task_id="t-hyp-1",
                task_name="Generate Hypotheses",
                description="Generate hypotheses",
                domain="Materials Science",
                research_question="LLZO conductivity hypotheses",
                parameters={"gap_ids": gap_ids},
            )
        )
        assert out.is_demo_output is False
        assert out.structured_data["total_candidates"] >= 1
