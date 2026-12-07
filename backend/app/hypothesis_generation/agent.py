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
from app.hypothesis_generation.schemas import (
    GenerateHypothesesRequest,
    GenerateHypothesesResponse,
)
from app.hypothesis_generation.services.hypothesis_generation_service import (
    HypothesisGenerationService,
)


class HypothesisGenerationAgent(BaseAgent):
    """Production Hypothesis Generation Agent implementing Module 02 BaseAgent."""

    def __init__(self, service: HypothesisGenerationService | None = None) -> None:
        self.agent_id = "agt-hyp-real-05"
        self.name = "Scientific Hypothesis Generation Agent"
        self.description = (
            "Transforms validated research gaps, knowledge graph relationships, and "
            "document evidence into structured, falsifiable scientific hypotheses."
        )
        self.agent_type = "hypothesis"
        self.capabilities = [AgentCapability.HYPOTHESIS_GENERATION]
        self.version = "0.7.0"
        self.is_demo = False
        self.allowed_tools = [
            "research_gap_reader",
            "knowledge_graph_query",
            "hypothesis_evaluator",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=90.0, max_retries=1)
        self.input_schema = GenerateHypothesesRequest.model_json_schema()
        self.output_schema = GenerateHypothesesResponse.model_json_schema()
        self._service = service or HypothesisGenerationService()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = task_input.parameters
        req = GenerateHypothesesRequest(
            research_id=task_input.research_id,
            research_question=params.get("research_question") or task_input.research_question,
            domain=task_input.domain,
            gap_ids=list(params.get("gap_ids") or []),
            document_ids=list(params.get("document_ids") or []),
            paper_ids=list(params.get("paper_ids") or []),
            max_candidates=int(params.get("max_candidates", 10)),
            constraints=params.get("constraints"),
        )

        async with AsyncSessionLocal() as db:
            res = await self._service.generate(db, req, persist=True)

        summary = (
            f"Generated {res.total_candidates} structured hypothesis candidate(s) "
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
            message="Hypothesis Generation pipeline ready.",
        )


def register_hypothesis_agent(
    registry: AgentRegistry, service: HypothesisGenerationService | None = None
) -> HypothesisGenerationAgent:
    agent = HypothesisGenerationAgent(service=service)
    registry.register_agent(agent, is_available=True)
    return agent
