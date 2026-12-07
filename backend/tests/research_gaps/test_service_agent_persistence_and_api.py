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
from app.knowledge_graph.api.endpoints import get_kg_doc_service, get_kg_store
from app.knowledge_graph.exceptions import GraphBackendUnavailableError
from app.knowledge_graph.storage.memory_store import InMemoryGraphStore
from app.main import create_app
from app.research_gaps.agent import (
    ResearchGapDiscoveryAgent,
    register_research_gap_agent,
)
from app.research_gaps.api.routes import get_gap_service
from app.research_gaps.schemas import DiscoverGapsRequest, GapValidationStatus
from app.research_gaps.services.gap_discovery_service import GapDiscoveryService
from tests.document_intelligence.pdf_fixtures import build_synthetic_scientific_pdf


class UnavailableGraphStore(InMemoryGraphStore):
    async def get_subgraph(self, **kwargs):
        raise GraphBackendUnavailableError("Simulated Neo4j outage")


@pytest.mark.asyncio
async def test_gap_discovery_partial_failure_when_graph_unavailable(tmp_path: Path):
    storage = LocalDocumentStorage(base_dir=tmp_path)
    doc_service = DocumentIntelligenceService(storage=storage)
    service = GapDiscoveryService(
        document_service=doc_service,
        graph_store=UnavailableGraphStore(),
    )

    async with AsyncSessionLocal() as db:
        res = await service.discover(
            db,
            DiscoverGapsRequest(
                research_question="What limits solid-state LLZO electrolyte assembly?",
                domain="Materials Science",
                keywords=["LLZO"],
            ),
            persist=False,
        )
    assert any("Knowledge graph unavailable" in w for w in res.warnings)


@pytest.mark.asyncio
async def test_research_gaps_api_and_agent_end_to_end(tmp_path: Path):
    app = create_app()
    storage = LocalDocumentStorage(base_dir=tmp_path)
    doc_service = DocumentIntelligenceService(storage=storage)
    kg_store = InMemoryGraphStore()
    gap_service = GapDiscoveryService(document_service=doc_service, graph_store=kg_store)

    app.dependency_overrides[get_doc_service] = lambda: doc_service
    app.dependency_overrides[get_kg_store] = lambda: kg_store
    app.dependency_overrides[get_kg_doc_service] = lambda: doc_service
    app.dependency_overrides[get_gap_service] = lambda: gap_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "fullName": "Dr. Gap Tester",
                "email": f"gap.{uuid.uuid4().hex[:8]}@genesis.edu",
                "password": "StrongPassword1",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['accessToken']}"}

        # Upload & process synthetic PDF
        up = await ac.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("llzo_gap.pdf", build_synthetic_scientific_pdf(), "application/pdf")},
        )
        doc_id = up.json()["id"]
        async with AsyncSessionLocal() as db:
            await doc_service.process_document(db, doc_id)

        # Ingest into Knowledge Graph
        ing = await ac.post(f"/api/v1/knowledge/ingest/documents/{doc_id}", headers=headers)
        assert ing.status_code == 202

        # Discover gaps
        disc = await ac.post(
            "/api/v1/research-gaps/discover",
            headers=headers,
            json={
                "researchQuestion": "What limits large-scale LLZO solid-state electrolyte assembly?",
                "domain": "Materials Science",
                "keywords": ["LLZO", "DFT"],
                "documentIds": [doc_id],
            },
        )
        assert disc.status_code == 200
        body = disc.json()
        assert body["totalCandidates"] >= 1
        gap_id = body["gaps"][0]["gapId"]

        # List gaps
        lst = await ac.get("/api/v1/research-gaps", headers=headers)
        assert lst.status_code == 200
        assert lst.json()["total"] >= 1

        # Retrieve single gap & opportunities
        detail = await ac.get(f"/api/v1/research-gaps/{gap_id}", headers=headers)
        assert detail.status_code == 200

        opps = await ac.get(f"/api/v1/research-gaps/{gap_id}/opportunities", headers=headers)
        assert opps.status_code == 200
        assert len(opps.json()) >= 1

        # Valid validation transition -> SUPPORTED
        val = await ac.patch(
            f"/api/v1/research-gaps/{gap_id}/validation",
            headers=headers,
            json={
                "status": GapValidationStatus.SUPPORTED.value,
                "explanation": "Verified by principal investigator.",
            },
        )
        assert val.status_code == 200
        assert val.json()["validationStatus"] == "SUPPORTED"
        assert val.json()["reviewedBy"] is not None

        # Agent registration & execution
        registry = build_default_registry(mock_agent_mode=True)
        register_research_gap_agent(registry, service=gap_service)
        selected = registry.select_agent_for_capability(
            AgentCapability.RESEARCH_GAP_IDENTIFICATION, allow_demo=True
        )
        assert isinstance(selected.instance, ResearchGapDiscoveryAgent)
        out = await selected.instance.execute(
            AgentTaskInput(
                workflow_id="wf-gap-1",
                research_id="res-gap-1",
                task_id="t-gap-1",
                task_name="Identify Gaps",
                description="Find gaps",
                domain="Materials Science",
                research_question="LLZO conductivity gaps",
                parameters={"document_ids": [doc_id]},
            )
        )
        assert out.is_demo_output is False
        assert out.structured_data["total_candidates"] >= 1
