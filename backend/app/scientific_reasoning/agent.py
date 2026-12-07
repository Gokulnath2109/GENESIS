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
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas import (
    AnalysisStatus,
    AnalyzeHypothesisRequest,
    ScientificAnalysisRecord,
)
from app.scientific_reasoning.services.hypothesis_reasoning_service import (
    HypothesisReasoningService,
)


class ScientificReasoningAgent(BaseAgent):
    """Production Scientific Reasoning & Mathematical Analysis Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        service: HypothesisReasoningService | None = None,
        repo: AnalysisRepository | None = None,
    ) -> None:
        self.agent_id = "agt-math-real-06"
        self.name = "Scientific Reasoning & Mathematical Analysis Agent"
        self.description = (
            "Performs safe symbolic math, numerical evaluation, dimensional consistency checks, "
            "statistical analysis, uncertainty propagation, and local sensitivity analysis."
        )
        self.agent_type = "mathematical_reasoning"
        self.capabilities = [AgentCapability.MATHEMATICAL_REASONING]
        self.version = "0.8.0"
        self.is_demo = False
        self.allowed_tools = [
            "symbolic_engine",
            "numerical_engine",
            "dimensional_analysis_engine",
            "statistical_engine",
            "uncertainty_engine",
            "sensitivity_engine",
            "constraint_engine",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.input_schema = AnalyzeHypothesisRequest.model_json_schema()
        self.output_schema = ScientificAnalysisRecord.model_json_schema()
        self._service = service or HypothesisReasoningService()
        self._repo = repo or AnalysisRepository()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = dict(task_input.parameters)
        if "research_id" not in params or params["research_id"] is None:
            params["research_id"] = task_input.research_id

        req = AnalyzeHypothesisRequest.model_validate(params)
        persist = bool(params.get("persist", True))

        async with AsyncSessionLocal() as db:
            record = await self._service.analyze_hypothesis(req, db=db)
            if persist:
                record = await self._repo.save_analysis(db, record)

        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=record.explanation,
            structured_data=record.model_dump(mode="json"),
            requires_human_review=(
                record.status == AnalysisStatus.MATHEMATICAL_INCONSISTENCY
            ),
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Scientific Reasoning & Mathematical Analysis engines ready.",
        )


def register_scientific_reasoning_agent(
    registry: AgentRegistry,
    service: HypothesisReasoningService | None = None,
    repo: AnalysisRepository | None = None,
) -> ScientificReasoningAgent:
    agent = ScientificReasoningAgent(service=service, repo=repo)
    registry.register_agent(agent, is_available=True)
    return agent
