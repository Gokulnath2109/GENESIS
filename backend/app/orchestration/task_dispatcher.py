import asyncio
import time
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from app.agents.base import BaseAgent
from app.agents.demo_agent import PermanentAgentError, TransientAgentError
from app.agents.schemas import AgentTaskInput, AgentTaskOutput
from app.core.logging import get_logger
from app.orchestration.state import PlannedTask, TaskStatus

logger = get_logger("task_dispatcher")


class ErrorCategory(StrEnum):
    TRANSIENT_INFRA = "transient_infrastructure"
    RATE_LIMIT = "rate_limit"
    VALIDATION = "validation"
    AGENT_EXECUTION = "agent_execution"
    PERMANENT = "permanent"


def classify_exception(exc: Exception) -> tuple[ErrorCategory, bool]:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError, TransientAgentError)):
        return ErrorCategory.TRANSIENT_INFRA, True
    if isinstance(exc, PermanentAgentError):
        return ErrorCategory.PERMANENT, False
    if isinstance(exc, ValueError):
        return ErrorCategory.VALIDATION, False
    return ErrorCategory.AGENT_EXECUTION, False


async def execute_task_with_controls(
    *,
    task: PlannedTask,
    agent: BaseAgent,
    workflow_id: str,
    research_id: str,
    domain: str,
    research_question: str,
    upstream_outputs: dict[str, Any],
    semaphore: asyncio.Semaphore,
    default_timeout_seconds: float,
) -> tuple[PlannedTask, AgentTaskOutput | None, tuple[ErrorCategory, bool, float | None] | None]:
    """Executes a single task with concurrency limits, timeout, and controlled retries."""
    timeout = min(default_timeout_seconds, agent.execution_limits.timeout_seconds)
    max_retries = min(task.retry_policy.max_retries, agent.execution_limits.max_retries)

    task.started_at = datetime.now(UTC).isoformat()
    task.status = TaskStatus.RUNNING
    started_perf = time.perf_counter()

    attempt = 0
    while True:
        try:
            async with semaphore:
                task_input = AgentTaskInput(
                    workflow_id=workflow_id,
                    research_id=research_id,
                    task_id=task.task_id,
                    task_name=task.name,
                    description=task.description,
                    domain=domain,
                    research_question=research_question,
                    upstream_outputs=upstream_outputs,
                    parameters=task.input_data,
                )
                output = await asyncio.wait_for(agent.execute(task_input), timeout=timeout)

            task.duration_ms = int((time.perf_counter() - started_perf) * 1000)
            task.completed_at = datetime.now(UTC).isoformat()
            task.output_data = output.model_dump()
            task.status = (
                TaskStatus.REQUIRES_REVIEW
                if output.requires_human_review
                else TaskStatus.COMPLETED
            )
            return task, output, None

        except Exception as exc:
            category, retryable = classify_exception(exc)
            if retryable and attempt < max_retries:
                backoff = task.retry_policy.initial_backoff_seconds * (
                    task.retry_policy.backoff_multiplier ** attempt
                )
                attempt += 1
                task.retry_count = attempt
                logger.warning(
                    "Retrying task after transient failure",
                    extra={
                        "workflow_id": workflow_id,
                        "task_id": task.task_id,
                        "agent_id": agent.agent_id,
                        "retry_count": attempt,
                    },
                )
                await asyncio.sleep(backoff)
                continue

            task.duration_ms = int((time.perf_counter() - started_perf) * 1000)
            task.completed_at = datetime.now(UTC).isoformat()
            task.status = TaskStatus.FAILED
            task.error_message = str(exc)
            return task, None, (category, retryable, None)
