import asyncio
import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.document_intelligence.agents.document_intelligence_agent import (
    DocumentIntelligenceAgent,
    register_document_intelligence_agent,
)
from app.document_intelligence.api.endpoints import get_doc_service
from app.document_intelligence.intake.storage import LocalDocumentStorage
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
)
from app.main import create_app
from tests.document_intelligence.pdf_fixtures import build_synthetic_scientific_pdf


@pytest.mark.asyncio
async def test_document_api_upload_process_extraction_and_delete(tmp_path: Path):
    app = create_app()
    storage = LocalDocumentStorage(base_dir=tmp_path)
    service = DocumentIntelligenceService(storage=storage)
    app.dependency_overrides[get_doc_service] = lambda: service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "fullName": "Dr. Doc Tester",
                "email": f"doc.{uuid.uuid4().hex[:8]}@genesis.edu",
                "password": "StrongPassword1",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['accessToken']}"}

        pdf_bytes = build_synthetic_scientific_pdf()
        upload_res = await ac.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("garnet_study.pdf", pdf_bytes, "application/pdf")},
        )
        assert upload_res.status_code == 201
        doc_id = upload_res.json()["id"]
        assert upload_res.json()["status"] == "uploaded"
        assert upload_res.json()["pageCount"] == 2

        # Duplicate upload rejected with 409
        dup_res = await ac.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": ("garnet_study_copy.pdf", pdf_bytes, "application/pdf")},
        )
        assert dup_res.status_code == 409

        # Trigger async processing (202 Accepted)
        proc_res = await ac.post(f"/api/v1/documents/{doc_id}/process", headers=headers)
        assert proc_res.status_code == 202

        await asyncio.sleep(0.5)

        status_res = await ac.get(f"/api/v1/documents/{doc_id}/status", headers=headers)
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "processed"

        ext_res = await ac.get(f"/api/v1/documents/{doc_id}/extraction", headers=headers)
        assert ext_res.status_code == 200
        ext_body = ext_res.json()
        assert ext_body["metadata"]["title"] == "Garnet Electrolyte Conductivity Study"
        assert len(ext_body["tables"]) == 1
        assert len(ext_body["entities"]) > 0
        assert len(ext_body["claims"]) > 0

        # Granular extraction endpoints
        sec_res = await ac.get(f"/api/v1/documents/{doc_id}/sections", headers=headers)
        assert sec_res.status_code == 200
        assert len(sec_res.json()) > 0

        del_res = await ac.delete(f"/api/v1/documents/{doc_id}", headers=headers)
        assert del_res.status_code == 204


@pytest.mark.asyncio
async def test_document_intelligence_agent_registration_and_execution(tmp_path: Path):
    registry = build_default_registry(mock_agent_mode=True)
    service = DocumentIntelligenceService(storage=LocalDocumentStorage(base_dir=tmp_path))
    register_document_intelligence_agent(registry, service=service)

    selected = registry.select_agent_for_capability(
        AgentCapability.DOCUMENT_INTELLIGENCE, allow_demo=True
    )
    assert isinstance(selected.instance, DocumentIntelligenceAgent)
    assert selected.metadata.is_demo is False

    # Missing document_id gracefully reports missing_input without crashing
    out = await selected.instance.execute(
        AgentTaskInput(
            workflow_id="wf-doc-1",
            research_id="res-doc-1",
            task_id="t-doc-1",
            task_name="Parse Document",
            description="Parse",
            domain="Materials Science",
            research_question="LLZO conductivity",
        )
    )
    assert out.is_demo_output is False
    assert out.structured_data["extraction_status"] == "missing_input"
