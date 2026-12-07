from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.schemas import (
    AgentCapability,
    AgentHealthStatus,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)
from app.db.session import AsyncSessionLocal
from app.research_gaps.schemas.request import DiscoverGapsRequest
from app.research_gaps.schemas.response import DiscoverGapsResponse
from app.research_gaps.services.gap_discovery_service import GapDiscoveryService


class ResearchGapDiscoveryAgent(BaseAgent):
    """Production Research Gap Discovery Agent implementing Module 02 BaseAgent."""

    def __init__(self, service: GapDiscoveryService | None = None) -> None:
        self.agent_id = "agt-gap-real-04"
        self.name = "Research Gap Discovery Agent"
        self.description = (
            "Analyzes literature, processed documents, and the knowledge graph to "
            "identify, score, validate, and explain research gaps and opportunities."
        )
        self.agent_type = "gap_analysis"
        self.capabilities = [AgentCapability.RESEARCH_GAP_IDENTIFICATION]
        self.version = "0.6.0"
        self.is_demo = False
        self.allowed_tools = [
            "literature_search",
            "document_extraction_reader",
            "knowledge_graph_query",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=90.0, max_retries=1)
        self.input_schema = DiscoverGapsRequest.model_json_schema()
        self.output_schema = DiscoverGapsResponse.model_json_schema()
        self._service = service or GapDiscoveryService()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = task_input.parameters
        req = DiscoverGapsRequest(
            research_id=task_input.research_id,
            research_question=params.get("research_question") or task_input.research_question,
            domain=task_input.domain,
            keywords=list(params.get("keywords") or []),
            document_ids=list(params.get("document_ids") or []),
            paper_ids=list(params.get("paper_ids") or []),
            max_results=int(params.get("max_results", 20)),
        )

        async with AsyncSessionLocal() as db:
            res = await self._service.discover(
                db,
                req,
                fetch_literature=bool(params.get("fetch_literature", False)),
                persist=True,
            )

        summary = (
            f"Discovered {res.total_candidates} research gap candidate(s) "
            f"for domain '{res.domain}'."
        )
        if res.warnings:
            summary += f" Warnings: {len(res.warnings)}."

        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=res.model_dump(mode="json"),
            requires_human_review=False,
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Research Gap Discovery pipeline ready.",
        )


def register_research_gap_agent(
    registry: AgentRegistry, service: GapDiscoveryService | None = None
) -> ResearchGapDiscoveryAgent:
    agent = ResearchGapDiscoveryAgent(service=service)
    registry.register_agent(agent, is_available=True)
    return agent
