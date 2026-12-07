import asyncio
from datetime import UTC, datetime
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.registry import AgentRegistry
from app.communication.event_bus import WorkflowEventBus
from app.communication.messages import WorkflowEvent, WorkflowEventType
from app.core.config import get_settings
from app.core.exceptions import AgentUnavailableError
from app.orchestration.dependency_resolver import (
    get_ready_task_ids,
    mark_blocked_tasks,
    validate_no_cycles,
)
from app.orchestration.planner import BaseResearchPlanner
from app.orchestration.state import PlannedTask, TaskStatus, WorkflowState
from app.orchestration.task_dispatcher import execute_task_with_controls


def build_orchestration_graph(
    *,
    registry: AgentRegistry,
    planner: BaseResearchPlanner,
    event_bus: WorkflowEventBus,
    checkpointer: Any | None = None,
):
    """
    Compiles the 10-node LangGraph workflow orchestration graph:
      1. request_validation
      2. research_planning
      3. task_dependency
      4. agent_selection
      5. task_dispatch
      6. parallel_execution
      7. result_collection
      8. execution_evaluation
      9. human_approval
     10. finalization
    """
    settings = get_settings()
    semaphore = asyncio.Semaphore(settings.max_concurrent_tasks)

    async def emit(
        state: WorkflowState,
        event_type: WorkflowEventType,
        payload: dict[str, Any] | None = None,
    ) -> None:
        await event_bus.publish(
            WorkflowEvent(
                event_type=event_type,
                workflow_id=state["workflow_id"],
                research_id=state["research_id"],
                payload=payload or {},
            )
        )

    async def request_validation(state: WorkflowState) -> dict[str, Any]:
        if not state.get("research_question") or not state.get("domain"):
            return {
                "status": "failed",
                "current_node": "request_validation",
                "error_message": "Missing required research_question or domain.",
            }
        await emit(
            state,
            WorkflowEventType.WORKFLOW_STARTED,
            {"research_title": state.get("research_title")},
        )
        return {"status": "running", "current_node": "request_validation"}

    async def research_planning(state: WorkflowState) -> dict[str, Any]:
        if state.get("status") == "failed":
            return {}
        await emit(
            state,
            WorkflowEventType.WORKFLOW_PLANNING,
            {"planner_type": planner.planner_type},
        )
        planned = await planner.create_plan(
            research_id=state["research_id"],
            research_question=state["research_question"],
            domain=state["domain"],
            objectives=state.get("objectives", []),
            workflow_id=state["workflow_id"],
            parameters=state.get("parameters", {}),
        )
        task_map = {t.task_id: t for t in planned}
        validate_no_cycles(task_map)

        serialized = {tid: t.model_dump() for tid, t in task_map.items()}
        for t in planned:
            await emit(
                state,
                WorkflowEventType.TASK_CREATED,
                {"task_id": t.task_id, "name": t.name, "dependencies": t.dependencies},
            )
        return {
            "current_node": "research_planning",
            "tasks": serialized,
            "results": state.get("results", {}),
        }

    async def task_dependency(state: WorkflowState) -> dict[str, Any]:
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        mark_blocked_tasks(tasks)
        ready_ids = get_ready_task_ids(tasks)
        return {
            "current_node": "task_dependency",
            "tasks": {tid: t.model_dump() for tid, t in tasks.items()},
            "ready_task_ids": ready_ids,
        }

    async def agent_selection(state: WorkflowState) -> dict[str, Any]:
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        selected = dict(state.get("selected_agents", {}))

        for tid in state.get("ready_task_ids", []):
            task = tasks[tid]
            try:
                reg = registry.select_agent_for_capability(
                    task.required_capability,
                    allow_demo=settings.mock_agent_mode,
                )
                task.assigned_agent_id = reg.metadata.agent_id
                selected[tid] = reg.metadata.agent_id
                await emit(
                    state,
                    WorkflowEventType.AGENT_SELECTED,
                    {
                        "task_id": tid,
                        "agent_id": reg.metadata.agent_id,
                        "is_demo": reg.metadata.is_demo,
                    },
                )
            except AgentUnavailableError as exc:
                task.status = TaskStatus.FAILED
                task.error_message = str(exc)
                await emit(
                    state,
                    WorkflowEventType.TASK_FAILED,
                    {"task_id": tid, "error": str(exc)},
                )

        return {
            "current_node": "agent_selection",
            "tasks": {tid: t.model_dump() for tid, t in tasks.items()},
            "selected_agents": selected,
        }

    async def task_dispatch(state: WorkflowState) -> dict[str, Any]:
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        dispatchable: list[str] = []
        for tid in state.get("ready_task_ids", []):
            if tasks[tid].status == TaskStatus.PENDING and tasks[tid].assigned_agent_id:
                tasks[tid].status = TaskStatus.QUEUED
                dispatchable.append(tid)
                await emit(
                    state,
                    WorkflowEventType.TASK_STARTED,
                    {"task_id": tid, "agent_id": tasks[tid].assigned_agent_id},
                )
        return {
            "current_node": "task_dispatch",
            "tasks": {tid: t.model_dump() for tid, t in tasks.items()},
            "ready_task_ids": dispatchable,
        }

    async def parallel_execution(state: WorkflowState) -> dict[str, Any]:
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        results = dict(state.get("results", {}))
        coros = []

        for tid in state.get("ready_task_ids", []):
            task = tasks[tid]
            agent_id = task.assigned_agent_id
            reg = registry.get(agent_id) if agent_id else None
            if not reg or not reg.instance:
                task.status = TaskStatus.FAILED
                task.error_message = f"Agent instance '{agent_id}' is not executable."
                continue
            upstream = {dep: results.get(dep) for dep in task.dependencies if dep in results}
            coros.append(
                execute_task_with_controls(
                    task=task,
                    agent=reg.instance,
                    workflow_id=state["workflow_id"],
                    research_id=state["research_id"],
                    domain=state["domain"],
                    research_question=state["research_question"],
                    upstream_outputs=upstream,
                    semaphore=semaphore,
                    default_timeout_seconds=settings.default_task_timeout_seconds,
                )
            )

        executed = await asyncio.gather(*coros) if coros else []
        for updated_task, output, err_info in executed:
            tasks[updated_task.task_id] = updated_task
            if output:
                results[updated_task.task_id] = output.model_dump()
                await emit(
                    state,
                    WorkflowEventType.TASK_COMPLETED,
                    {
                        "task_id": updated_task.task_id,
                        "agent_id": updated_task.assigned_agent_id,
                        "status": updated_task.status.value,
                    },
                )
            elif err_info:
                await emit(
                    state,
                    WorkflowEventType.TASK_FAILED,
                    {
                        "task_id": updated_task.task_id,
                        "agent_id": updated_task.assigned_agent_id,
                        "error": updated_task.error_message,
                        "category": err_info[0].value,
                    },
                )

        return {
            "current_node": "parallel_execution",
            "tasks": {tid: t.model_dump() for tid, t in tasks.items()},
            "results": results,
        }

    async def result_collection(state: WorkflowState) -> dict[str, Any]:
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        review_tasks = [t for t in tasks.values() if t.status == TaskStatus.REQUIRES_REVIEW]
        pending_approval = None
        if review_tasks:
            first = review_tasks[0]
            pending_approval = {
                "task_id": first.task_id,
                "agent_id": first.assigned_agent_id,
                "reason": (first.output_data or {}).get("review_reason")
                or f"Human review required for task '{first.name}'.",
            }
        return {
            "current_node": "result_collection",
            "pending_approval": pending_approval,
        }

    async def execution_evaluation(state: WorkflowState) -> dict[str, Any]:
        return {"current_node": "execution_evaluation"}

    async def human_approval(state: WorkflowState) -> dict[str, Any]:
        approval = state.get("pending_approval") or {}
        await emit(
            state,
            WorkflowEventType.APPROVAL_REQUIRED,
            approval,
        )
        decision_payload = interrupt(
            {
                "workflow_id": state["workflow_id"],
                "task_id": approval.get("task_id"),
                "agent_id": approval.get("agent_id"),
                "reason": approval.get("reason", "Human review required."),
            }
        )
        decision = (
            decision_payload.get("decision")
            if isinstance(decision_payload, dict)
            else str(decision_payload)
        )
        await emit(
            state,
            WorkflowEventType.APPROVAL_RECEIVED,
            {"task_id": approval.get("task_id"), "decision": decision},
        )

        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        tid = approval.get("task_id")
        if tid and tid in tasks:
            if decision == "approve":
                tasks[tid].status = TaskStatus.COMPLETED
            else:
                tasks[tid].status = TaskStatus.FAILED
                tasks[tid].error_message = "Rejected during human review checkpoint."

        return {
            "current_node": "human_approval",
            "tasks": {k: v.model_dump() for k, v in tasks.items()},
            "pending_approval": None,
            "approval_decision": decision,
        }

    async def finalization(state: WorkflowState) -> dict[str, Any]:
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state.get("tasks", {}).items()}
        mark_blocked_tasks(tasks)
        has_failures = any(t.status == TaskStatus.FAILED for t in tasks.values())
        if state.get("cancelled"):
            final_status = "paused"
            event_type = WorkflowEventType.WORKFLOW_CANCELLED
        elif state.get("status") == "failed" or has_failures:
            final_status = "failed"
            event_type = WorkflowEventType.WORKFLOW_FAILED
        else:
            final_status = "completed"
            event_type = WorkflowEventType.WORKFLOW_COMPLETED

        await emit(
            state,
            event_type,
            {"status": final_status, "completed_at": datetime.now(UTC).isoformat()},
        )
        return {
            "current_node": "finalization",
            "status": final_status,
            "tasks": {k: v.model_dump() for k, v in tasks.items()},
        }

    def route_after_validation(state: WorkflowState) -> str:
        return "finalization" if state.get("status") == "failed" else "research_planning"

    def route_after_evaluation(state: WorkflowState) -> str:
        if state.get("cancelled"):
            return "finalization"
        if state.get("pending_approval"):
            return "human_approval"
        tasks = {tid: PlannedTask.model_validate(d) for tid, d in state["tasks"].items()}
        mark_blocked_tasks(tasks)
        ready = get_ready_task_ids(tasks)
        if ready:
            return "task_dependency"
        return "finalization"

    def route_after_approval(state: WorkflowState) -> str:
        if state.get("approval_decision") == "approve":
            return "task_dependency"
        return "finalization"

    builder = StateGraph(WorkflowState)
    builder.add_node("request_validation", request_validation)
    builder.add_node("research_planning", research_planning)
    builder.add_node("task_dependency", task_dependency)
    builder.add_node("agent_selection", agent_selection)
    builder.add_node("task_dispatch", task_dispatch)
    builder.add_node("parallel_execution", parallel_execution)
    builder.add_node("result_collection", result_collection)
    builder.add_node("execution_evaluation", execution_evaluation)
    builder.add_node("human_approval", human_approval)
    builder.add_node("finalization", finalization)

    builder.add_edge(START, "request_validation")
    builder.add_conditional_edges(
        "request_validation",
        route_after_validation,
        {"research_planning": "research_planning", "finalization": "finalization"},
    )
    builder.add_edge("research_planning", "task_dependency")
    builder.add_edge("task_dependency", "agent_selection")
    builder.add_edge("agent_selection", "task_dispatch")
    builder.add_edge("task_dispatch", "parallel_execution")
    builder.add_edge("parallel_execution", "result_collection")
    builder.add_edge("result_collection", "execution_evaluation")
    builder.add_conditional_edges(
        "execution_evaluation",
        route_after_evaluation,
        {
            "human_approval": "human_approval",
            "task_dependency": "task_dependency",
            "finalization": "finalization",
        },
    )
    builder.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {"task_dependency": "task_dependency", "finalization": "finalization"},
    )
    builder.add_edge("finalization", END)

    active_checkpointer = checkpointer or MemorySaver()
    return builder.compile(checkpointer=active_checkpointer)
