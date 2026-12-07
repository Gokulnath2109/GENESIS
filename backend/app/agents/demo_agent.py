import asyncio

from app.agents.base import BaseAgent
from app.agents.schemas import (
    AgentCapability,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)


class TransientAgentError(RuntimeError):
    """Raised when an agent encounters a retryable transient failure."""


class PermanentAgentError(ValueError):
    """Raised when an agent encounters a non-retryable permanent failure."""


class DemoAgent(BaseAgent):
    """
    Development-only demonstration agent for verifying orchestration mechanics.
    Outputs are explicitly tagged `is_demo_output=True` and never represent
    real scientific discoveries.
    """

    def __init__(
        self,
        agent_id: str,
        name: str,
        description: str,
        agent_type: str,
        capabilities: list[AgentCapability],
        allowed_tools: list[str] | None = None,
        requires_review: bool = False,
    ) -> None:
        self.agent_id = agent_id
        self.name = name
        self.description = description
        self.agent_type = agent_type
        self.capabilities = capabilities
        self.version = "0.1.0-demo"
        self.is_demo = True
        self.allowed_tools = allowed_tools or []
        self.execution_limits = ExecutionLimits(timeout_seconds=15.0, max_retries=2)
        self.input_schema = AgentTaskInput.model_json_schema()
        self.output_schema = AgentTaskOutput.model_json_schema()
        self._requires_review = requires_review

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        await asyncio.sleep(0.05)

        if task_input.parameters.get("simulate_transient_error"):
            raise TransientAgentError(
                f"[DEMO] Transient timeout in {self.agent_id} for task {task_input.task_id}"
            )
        if task_input.parameters.get("simulate_permanent_error"):
            raise PermanentAgentError(
                f"[DEMO] Permanent schema error in {self.agent_id} for task {task_input.task_id}"
            )

        needs_review = self._requires_review or bool(
            task_input.parameters.get("require_human_review")
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="requires_review" if needs_review else "completed",
            is_demo_output=True,
            summary=(
                f"[DEMO OUTPUT] {self.name} processed '{task_input.task_name}' "
                f"for domain '{task_input.domain}'."
            ),
            structured_data={
                "demo_notice": "Development placeholder output — not scientific analysis.",
                "capability_used": [c.value for c in self.capabilities],
                "upstream_task_count": len(task_input.upstream_outputs),
            },
            requires_human_review=needs_review,
            review_reason=(
                f"[DEMO] Human review checkpoint triggered by {self.name}."
                if needs_review
                else None
            ),
        )
