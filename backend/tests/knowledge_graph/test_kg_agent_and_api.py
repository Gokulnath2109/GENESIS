import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.document_intelligence.intake.storage import LocalDocumentStorage
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
)
from app.knowledge_graph.agents.knowledge_graph_agent import (
    KnowledgeGraphAgent,
    register_knowledge_graph_agent,
)
from app.knowledge_graph.api.endpoints import get_kg_doc_service, get_kg_store
from app.knowledge_graph.storage.memory_store import InMemoryGraphStore
from app.main import create_app
from tests.document_intelligence.pdf_fixtures import build_synthetic_scientific_pdf


@pytest.mark.asyncio
async def test_knowledge_graph_agent_and_api_end_to_end(tmp_path: Path):
    app = create_app()
    storage = LocalDocumentStorage(base_dir=tmp_path)
    doc_service = DocumentIntelligenceService(storage=storage)
    kg_store = InMemoryGraphStore()

    app.dependency_overrides[get_kg_store] = lambda: kg_store
    app.dependency_overrides[get_kg_doc_service] = lambda: doc_service

    # Also override document_intelligence endpoint service
    from app.document_intelligence.api.endpoints import get_doc_service

    app.dependency_overrides[get_doc_service] = lambda: doc_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "fullName": "Dr. KG Tester",
                "email": f"kg.{uuid.uuid4().hex[:8]}@genesis.edu",
                "password": "StrongPassword1",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['accessToken']}"}

        # Upload & process a synthetic PDF via Module 04
        up = await ac.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("llzo.pdf", build_synthetic_scientific_pdf(), "application/pdf")},
        )
        doc_id = up.json()["id"]

        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            await doc_service.process_document(db, doc_id)

        # Ingest into Module 05 Knowledge Graph
        ing = await ac.post(
            f"/api/v1/knowledge/ingest/documents/{doc_id}", headers=headers
        )
        assert ing.status_code == 202
        assert ing.json()["entitiesUpserted"] >= 2

        # React Flow graph endpoint (Module 01 compatible)
        rf = await ac.get("/api/v1/knowledge/graph", headers=headers)
        assert rf.status_code == 200
        assert rf.json()["moduleAvailable"] is True
        assert len(rf.json()["nodes"]) >= 2

        # Search entities & verify relationship
        ents = await ac.get("/api/v1/knowledge/entities?q=Li7La3Zr2O12", headers=headers)
        assert ents.status_code == 200
        assert len(ents.json()) == 1

        stats = await ac.get("/api/v1/knowledge/graph/statistics", headers=headers)
        assert stats.status_code == 200
        assert stats.json()["entityCount"] >= 2

        # Test KnowledgeGraphAgent registration & execution
        registry = build_default_registry(mock_agent_mode=True)
        register_knowledge_graph_agent(registry, store=kg_store, doc_service=doc_service)
        selected = registry.select_agent_for_capability(
            AgentCapability.KNOWLEDGE_GRAPH_CONSTRUCTION, allow_demo=True
        )
        assert isinstance(selected.instance, KnowledgeGraphAgent)
        out = await selected.instance.execute(
            AgentTaskInput(
                workflow_id="wf-kg",
                research_id="res-kg",
                task_id="t-kg",
                task_name="Build KG",
                description="Build KG",
                domain="Materials Science",
                research_question="LLZO conductivity",
            )
        )
        assert out.is_demo_output is False
