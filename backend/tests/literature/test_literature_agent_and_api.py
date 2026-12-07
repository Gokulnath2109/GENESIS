import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.literature.agents.literature_agent import LiteratureAgent, register_literature_agent
from app.literature.api.endpoints import get_search_service
from app.literature.providers.base import BaseLiteratureProvider
from app.literature.schemas import (
    LiteratureSearchRequest,
    NormalizedQuery,
    Paper,
    ProviderHealthInfo,
)
from app.literature.search_service import LiteratureSearchService
from app.main import create_app


class MockLitProvider(BaseLiteratureProvider):
    provider_name = "openalex"

    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        return [
            Paper(
                paper_id="doi:10.1038/mock-01",
                title="Mocked Garnet Electrolyte Benchmark",
                abstract="Benchmark conductivity study.",
                doi="10.1038/mock-01",
                publication_year=2025,
                is_open_access=True,
                source_providers=["openalex"],
                provider_record_ids={"openalex": "W999"},
            )
        ]

    async def get_paper(self, identifier: str) -> Paper | None:
        if "mock-01" in identifier:
            return Paper(
                paper_id="doi:10.1038/mock-01",
                title="Mocked Garnet Electrolyte Benchmark",
                doi="10.1038/mock-01",
                source_providers=["openalex"],
            )
        return None

    async def health_check(self) -> ProviderHealthInfo:
        return ProviderHealthInfo(provider="openalex", healthy=True, message="Mock healthy")


@pytest.mark.asyncio
async def test_literature_agent_integration_and_registry_priority():
    registry = build_default_registry(mock_agent_mode=True)
    service = LiteratureSearchService(providers=[MockLitProvider()])
    register_literature_agent(registry, search_service=service)

    selected = registry.select_agent_for_capability(
        AgentCapability.LITERATURE_RETRIEVAL, allow_demo=True
    )
    assert isinstance(selected.instance, LiteratureAgent)
    assert selected.metadata.is_demo is False

    output = await selected.instance.execute(
        AgentTaskInput(
            workflow_id="wf-1",
            research_id="res-1",
            task_id="t-1",
            task_name="Retrieve Literature",
            description="Search",
            domain="Materials Science",
            research_question="garnet electrolyte conductivity",
        )
    )
    assert output.is_demo_output is False
    assert output.structured_data["total_unique"] == 1


@pytest.mark.asyncio
async def test_literature_api_endpoints():
    app = create_app()
    mock_service = LiteratureSearchService(providers=[MockLitProvider()])
    app.dependency_overrides[get_search_service] = lambda: mock_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "fullName": "Dr. Lit Tester",
                "email": f"lit.{uuid.uuid4().hex[:8]}@genesis.edu",
                "password": "StrongPassword1",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['accessToken']}"}

        providers = await ac.get("/api/v1/literature/providers", headers=headers)
        assert providers.status_code == 200
        assert providers.json()[0]["provider"] == "openalex"

        health = await ac.get("/api/v1/literature/providers/health", headers=headers)
        assert health.status_code == 200
        assert health.json()[0]["healthy"] is True

        search = await ac.post(
            "/api/v1/literature/search",
            headers=headers,
            json={"query": "garnet electrolyte", "max_results": 10},
        )
        assert search.status_code == 200
        assert search.json()["total_unique"] == 1

        paper = await ac.get("/api/v1/literature/papers/doi:10.1038/mock-01", headers=headers)
        assert paper.status_code == 200
        assert paper.json()["doi"] == "10.1038/mock-01"


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_LITERATURE_TESTS") != "1",
    reason="Live external API smoke tests disabled by default.",
)
@pytest.mark.asyncio
async def test_live_openalex_smoke():
    service = LiteratureSearchService()
    res = await service.search(
        LiteratureSearchRequest(
            query="solid state lithium electrolyte",
            providers=["openalex"],
            max_results=3,
        )
    )
    assert res.total_unique >= 1
