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
from app.scientific_criticism.repositories.review_repository import ReviewRepository
from app.scientific_criticism.schemas import (
    CreateReviewRequest,
    ScientificReviewRecord,
)
from app.scientific_criticism.services.criticism_service import (
    ScientificCriticismService,
)


class ScientificCriticismAgent(BaseAgent):
    """Production Scientific Criticism & Debate Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        service: ScientificCriticismService | None = None,
        repo: ReviewRepository | None = None,
    ) -> None:
        self.agent_id = "agt-crit-real-09"
        self.name = "Scientific Criticism & Multi-Perspective Debate Agent"
        self.description = (
            "Conducts independent multi-role scientific criticism, bounded debate, "
            "rebuttal evaluation, consensus/disagreement analysis, and readiness assessment."
        )
        self.agent_type = "critic"
        self.capabilities = [AgentCapability.SCIENTIFIC_CRITIQUE]
        self.version = "0.11.0"
        self.is_demo = False
        self.allowed_tools = [
            "methodology_reviewer",
            "mathematical_reviewer",
            "statistical_reviewer",
            "experimental_design_reviewer",
            "simulation_reviewer",
            "literature_reviewer",
            "reproducibility_reviewer",
            "alternative_explanation_reviewer",
            "safety_ethics_reviewer",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.input_schema = CreateReviewRequest.model_json_schema()
        self.output_schema = ScientificReviewRecord.model_json_schema()
        self._service = service or ScientificCriticismService()
        self._repo = repo or ReviewRepository()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = dict(task_input.parameters)
        if "research_id" not in params or params["research_id"] is None:
            params["research_id"] = task_input.research_id
        if "domain" not in params or not params["domain"]:
            params["domain"] = task_input.domain

        req = CreateReviewRequest.model_validate(params)
        persist = bool(params.get("persist", True))

        record = self._service.create_review_record(req)
        async with AsyncSessionLocal() as db:
            record = await self._service.execute_review(db, record)
            if persist:
                record = await self._repo.save_review(db, record)

        readiness = record.final_assessment.readiness.value if record.final_assessment else "UNKNOWN"
        requires_human = (
            record.final_assessment.human_review_required if record.final_assessment else True
        )
        summary = (
            f"Completed scientific review '{record.review_id}' with {len(record.criticisms)} criticism(s); "
            f"readiness={readiness}."
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=record.model_dump(mode="json"),
            requires_human_review=requires_human,
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Scientific Criticism & Debate reviewers ready.",
        )


def register_scientific_criticism_agent(
    registry: AgentRegistry,
    service: ScientificCriticismService | None = None,
    repo: ReviewRepository | None = None,
) -> ScientificCriticismAgent:
    agent = ScientificCriticismAgent(service=service, repo=repo)
    registry.register_agent(agent, is_available=True)
    return agent
