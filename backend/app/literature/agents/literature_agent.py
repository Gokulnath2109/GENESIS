from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.schemas import (
    AgentCapability,
    AgentHealthStatus,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)
from app.literature.schemas import LiteratureSearchRequest, LiteratureSearchResponse
from app.literature.search_service import (
    LiteratureSearchService,
    get_literature_search_service,
)


class LiteratureAgent(BaseAgent):
    """Production Literature Retrieval Agent backed by multi-source academic adapters."""

    def __init__(self, search_service: LiteratureSearchService | None = None) -> None:
        self.agent_id = "agt-lit-real-01"
        self.name = "Scientific Literature Retrieval Agent"
        self.description = (
            "Searches OpenAlex, Semantic Scholar, Crossref, and arXiv, "
            "normalizes metadata, deduplicates records, and ranks publications."
        )
        self.agent_type = "literature"
        self.capabilities = [AgentCapability.LITERATURE_RETRIEVAL]
        self.version = "0.3.0"
        self.is_demo = False
        self.allowed_tools = [
            "openalex_api",
            "semantic_scholar_api",
            "crossref_api",
            "arxiv_api",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=25.0, max_retries=1)
        self.input_schema = LiteratureSearchRequest.model_json_schema()
        self.output_schema = LiteratureSearchResponse.model_json_schema()
        self._search_service = search_service or get_literature_search_service()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = task_input.parameters
        req = LiteratureSearchRequest(
            query=params.get("query") or task_input.research_question,
            keywords=list(params.get("keywords") or []),
            authors=list(params.get("authors") or []),
            doi=params.get("doi"),
            year_from=params.get("year_from"),
            year_to=params.get("year_to"),
            domain=task_input.domain,
            open_access_only=bool(params.get("open_access_only", False)),
            max_results=int(params.get("max_results", 20)),
            page_size=int(params.get("page_size", 20)),
            sort_by=params.get("sort_by", "relevance"),
            providers=params.get("providers"),
        )

        result = await self._search_service.search(req)
        summary = (
            f"Retrieved {result.total_unique} unique publications "
            f"({result.total_retrieved} raw) from {len(result.successful_providers)} providers."
        )
        if result.failed_providers:
            summary += f" Failed providers: {', '.join(result.failed_providers)}."

        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=result.model_dump(mode="json"),
            requires_human_review=False,
        )

    async def health_check(self) -> AgentHealthStatus:
        checks = await self._search_service.check_providers_health()
        healthy_count = sum(1 for c in checks if c.healthy)
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=healthy_count > 0,
            is_demo=False,
            message=f"{healthy_count}/{len(checks)} academic literature providers reachable.",
        )


def register_literature_agent(
    registry: AgentRegistry, search_service: LiteratureSearchService | None = None
) -> LiteratureAgent:
    agent = LiteratureAgent(search_service=search_service)
    registry.register_agent(agent, is_available=True)
    return agent
