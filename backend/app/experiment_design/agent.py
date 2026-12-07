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
from app.experiment_design.repositories.experiment_repository import ExperimentRepository
from app.experiment_design.schemas import (
    DesignExperimentRequest,
    DesignExperimentResponse,
    SafetyReviewStatus,
)
from app.experiment_design.services.experiment_design_service import (
    ExperimentDesignService,
)


class ExperimentDesignAgent(BaseAgent):
    """Production Experiment Design Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        service: ExperimentDesignService | None = None,
        repo: ExperimentRepository | None = None,
    ) -> None:
        self.agent_id = "agt-exp-real-07"
        self.name = "Experiment Design & DOE Agent"
        self.description = (
            "Converts structured hypotheses and mathematical models into reproducible "
            "experiment designs, DOE matrices, sample-size plans, statistical plans, "
            "feasibility assessments, and safety review specifications."
        )
        self.agent_type = "experiment_design"
        self.capabilities = [AgentCapability.EXPERIMENT_DESIGN]
        self.version = "0.9.0"
        self.is_demo = False
        self.allowed_tools = [
            "hypothesis_reader",
            "mathematical_analysis_reader",
            "doe_engine",
            "sample_size_planner",
            "safety_screener",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.input_schema = DesignExperimentRequest.model_json_schema()
        self.output_schema = DesignExperimentResponse.model_json_schema()
        self._service = service or ExperimentDesignService()
        self._repo = repo or ExperimentRepository()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = dict(task_input.parameters)
        if "research_id" not in params or params["research_id"] is None:
            params["research_id"] = task_input.research_id
        if "research_question" not in params or not params["research_question"]:
            params["research_question"] = task_input.research_question
        if "domain" not in params or not params["domain"]:
            params["domain"] = task_input.domain

        req = DesignExperimentRequest.model_validate(params)
        persist = bool(params.get("persist", True))

        async with AsyncSessionLocal() as db:
            response = await self._service.generate_designs(req, db=db)
            if persist and response.designs:
                response.designs = await self._repo.save_many(db, response.designs)

        requires_review = any(
            d.safety_review.safety_status == SafetyReviewStatus.REVIEW_REQUIRED
            for d in response.designs
        )
        summary = (
            f"Generated {response.total_candidates} candidate experiment design(s) "
            f"with status {response.status.value}."
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=response.model_dump(mode="json"),
            requires_human_review=requires_review,
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Experiment Design & DOE engines ready.",
        )


def register_experiment_design_agent(
    registry: AgentRegistry,
    service: ExperimentDesignService | None = None,
    repo: ExperimentRepository | None = None,
) -> ExperimentDesignAgent:
    agent = ExperimentDesignAgent(service=service, repo=repo)
    registry.register_agent(agent, is_available=True)
    return agent
