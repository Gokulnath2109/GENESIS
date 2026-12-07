from abc import ABC, abstractmethod
from typing import Any

from app.agents.schemas import (
    AgentCapability,
    AgentHealthStatus,
    AgentMetadata,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)


class BaseAgent(ABC):
    """Abstract contract that every specialized GENESIS scientific agent must implement."""

    agent_id: str
    name: str
    description: str
    agent_type: str
    capabilities: list[AgentCapability]
    version: str = "0.1.0"
    is_demo: bool = False
    allowed_tools: list[str] = []
    execution_limits: ExecutionLimits = ExecutionLimits()
    input_schema: dict[str, Any] = {}
    output_schema: dict[str, Any] = {}

    def metadata(self, is_available: bool = True) -> AgentMetadata:
        return AgentMetadata(
            agent_id=self.agent_id,
            name=self.name,
            description=self.description,
            agent_type=self.agent_type,
            capabilities=self.capabilities,
            version=self.version,
            is_available=is_available,
            is_demo=self.is_demo,
            allowed_tools=list(self.allowed_tools),
            execution_limits=self.execution_limits,
            input_schema=self.input_schema,
            output_schema=self.output_schema,
        )

    @abstractmethod
    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        """Execute the assigned research task and return a structured output."""

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=self.is_demo,
            message="Agent ready.",
        )
