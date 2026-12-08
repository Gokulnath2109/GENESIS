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
from app.scientific_validation.repositories.validation_repository import (
    ValidationRepository,
)
from app.scientific_validation.schemas import (
    CreateValidationRequest,
    OverallRecommendation,
    ValidationRunRecord,
)
from app.scientific_validation.services.validation_service import (
    ScientificValidationService,
)


class ScientificValidationAgent(BaseAgent):
    """Production Scientific Validation Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        service: ScientificValidationService | None = None,
        repo: ValidationRepository | None = None,
    ) -> None:
        self.agent_id = "agt-val-real-10"
        self.name = "Scientific Validation & Verification Agent"
        self.description = (
            "Performs independent multi-level scientific validation across provenance, evidence, "
            "mathematical verification, statistical replay, experimental readiness, simulation verification, "
            "and reproducibility."
        )
        self.agent_type = "validation"
        self.capabilities = [AgentCapability.EVIDENCE_VALIDATION]
        self.version = "0.12.0"
        self.is_demo = False
        self.allowed_tools = [
            "structural_validator",
            "provenance_validator",
            "evidence_validator",
            "mathematical_validator",
            "statistical_validator",
            "experimental_validator",
            "simulation_validator",
            "reproducibility_validator",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.input_schema = CreateValidationRequest.model_json_schema()
        self.output_schema = ValidationRunRecord.model_json_schema()
        self._service = service or ScientificValidationService()
        self._repo = repo or ValidationRepository()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = dict(task_input.parameters)
        if "research_id" not in params or params["research_id"] is None:
            params["research_id"] = task_input.research_id

        req = CreateValidationRequest.model_validate(params)
        persist = bool(params.get("persist", True))

        run = self._service.create_run_record(req)
        async with AsyncSessionLocal() as db:
            run = await self._service.execute_run(db, run)
            if persist:
                run = await self._repo.save_run(db, run)

        rec = (
            run.assessment.overall_recommendation
            if run.assessment
            else OverallRecommendation.INCONCLUSIVE
        )
        requires_human = rec in (
            OverallRecommendation.NEEDS_HUMAN_REVIEW,
            OverallRecommendation.BLOCKED,
            OverallRecommendation.VALIDATION_FAILED,
        )
        summary = (
            f"Completed validation '{run.validation_id}' ({run.target_type.value}): "
            f"{rec.value}."
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=run.model_dump(mode="json"),
            requires_human_review=requires_human,
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Scientific Validation 8-level validators ready.",
        )


def register_scientific_validation_agent(
    registry: AgentRegistry,
    service: ScientificValidationService | None = None,
    repo: ValidationRepository | None = None,
) -> ScientificValidationAgent:
    agent = ScientificValidationAgent(service=service, repo=repo)
    registry.register_agent(agent, is_available=True)
    return agent
