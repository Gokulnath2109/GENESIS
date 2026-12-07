import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry, get_agent_registry
from app.communication.event_bus import WorkflowEventBus, get_event_bus
from app.communication.messages import WorkflowEvent, WorkflowEventType
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger, workflow_id_ctx
from app.db.models.entities import (
    HumanApprovalModel,
    ResearchProjectModel,
    ResearchWorkflowModel,
    WorkflowEventModel,
    WorkflowTaskModel,
)
from app.db.session import AsyncSessionLocal
from app.orchestration.graph import build_orchestration_graph
from app.orchestration.planner import BaseResearchPlanner, DeterministicBaselinePlanner
from app.orchestration.state import WorkflowState

logger = get_logger("orchestration.engine")


class OrchestrationEngine:
    """
    Central Orchestration Engine coordinating LangGraph execution,
    SQLAlchemy persistence, human-in-the-loop checkpoints, and SSE events.
    """

    def __init__(
        self,
        *,
        registry: AgentRegistry | None = None,
        planner: BaseResearchPlanner | None = None,
        event_bus: WorkflowEventBus | None = None,
        checkpointer: Any | None = None,
    ) -> None:
        self.registry = registry or get_agent_registry()
        self.planner = planner or DeterministicBaselinePlanner()
        self.event_bus = event_bus or get_event_bus()
        self.checkpointer = checkpointer or MemorySaver()
        self.graph = build_orchestration_graph(
            registry=self.registry,
            planner=self.planner,
            event_bus=self.event_bus,
            checkpointer=self.checkpointer,
        )
        self._running_tasks: dict[str, asyncio.Task[None]] = {}

    async def start_workflow(
        self,
        db: AsyncSession,
        *,
        project: ResearchProjectModel,
        idempotency_key: str | None = None,
        parameters: dict[str, Any] | None = None,
        run_in_background: bool = True,
    ) -> ResearchWorkflowModel:
        if idempotency_key:
            existing = await db.scalar(
                select(ResearchWorkflowModel).where(
                    ResearchWorkflowModel.idempotency_key == idempotency_key
                )
            )
            if existing:
                return existing

        workflow_id = str(uuid.uuid4())
        thread_id = f"thread-{workflow_id}"
        workflow = ResearchWorkflowModel(
            id=workflow_id,
            project_id=project.id,
            thread_id=thread_id,
            idempotency_key=idempotency_key,
            status="queued",
            current_node="request_validation",
            planner_type=self.planner.planner_type,
            started_at=datetime.now(UTC),
        )
        project.status = "running"
        project.current_stage = "Workflow Queued"
        db.add(workflow)
        await db.commit()
        await db.refresh(workflow)

        await self.event_bus.publish(
            WorkflowEvent(
                event_type=WorkflowEventType.WORKFLOW_CREATED,
                workflow_id=workflow_id,
                research_id=project.id,
                payload={"project_title": project.title},
            )
        )

        initial_state: WorkflowState = {
            "workflow_id": workflow_id,
            "research_id": project.id,
            "research_title": project.title,
            "research_question": project.research_question,
            "domain": project.domain,
            "objectives": list(project.objectives or []),
            "constraints": project.constraints,
            "parameters": parameters or {},
            "status": "queued",
            "current_node": "request_validation",
            "tasks": {},
            "ready_task_ids": [],
            "selected_agents": {},
            "results": {},
            "pending_approval": None,
            "cancelled": False,
        }

        if run_in_background:
            # Local development execution runner (production deployments use Redis worker adapter)
            task = asyncio.create_task(
                self._execute_graph(workflow_id=workflow_id, initial_state=initial_state)
            )
            self._running_tasks[workflow_id] = task
        else:
            await self._execute_graph(workflow_id=workflow_id, initial_state=initial_state)
            await db.refresh(workflow)

        return workflow

    async def _execute_graph(
        self,
        *,
        workflow_id: str,
        initial_state: WorkflowState | None = None,
        resume_command: Command | None = None,
    ) -> None:
        token = workflow_id_ctx.set(workflow_id)
        try:
            async with AsyncSessionLocal() as db:
                wf = await db.get(ResearchWorkflowModel, workflow_id)
                if not wf:
                    return
                config = {"configurable": {"thread_id": wf.thread_id}}

                if resume_command is not None:
                    result = await self.graph.ainvoke(resume_command, config=config)
                else:
                    result = await self.graph.ainvoke(initial_state, config=config)

                await self._sync_state_to_db(db, wf, result)
        except asyncio.CancelledError:
            async with AsyncSessionLocal() as db:
                wf = await db.get(ResearchWorkflowModel, workflow_id)
                if wf:
                    wf.status = "paused"
                    wf.current_node = "cancelled"
                    await db.commit()
        except Exception as exc:
            logger.exception("Workflow execution error: %s", exc)
            async with AsyncSessionLocal() as db:
                wf = await db.get(ResearchWorkflowModel, workflow_id)
                if wf:
                    wf.status = "failed"
                    wf.error_message = str(exc)
                    await db.commit()
        finally:
            self._running_tasks.pop(workflow_id, None)
            workflow_id_ctx.reset(token)

    async def _sync_state_to_db(
        self,
        db: AsyncSession,
        wf: ResearchWorkflowModel,
        state: dict[str, Any],
    ) -> None:
        snapshot = await self.graph.aget_state({"configurable": {"thread_id": wf.thread_id}})
        interrupted = bool(snapshot.next and "human_approval" in snapshot.next)

        if interrupted or state.get("pending_approval"):
            wf.status = "paused"
            wf.current_node = "human_approval"
            approval_info = state.get("pending_approval") or {}
            existing_approval = await db.scalar(
                select(HumanApprovalModel).where(
                    HumanApprovalModel.workflow_id == wf.id,
                    HumanApprovalModel.status == "pending",
                )
            )
            if not existing_approval:
                db.add(
                    HumanApprovalModel(
                        workflow_id=wf.id,
                        task_id=approval_info.get("task_id"),
                        agent_id=approval_info.get("agent_id"),
                        reason=approval_info.get("reason", "Human review required."),
                        status="pending",
                    )
                )
        else:
            wf.status = state.get("status", wf.status)
            wf.current_node = state.get("current_node", wf.current_node)
            if wf.status in ("completed", "failed"):
                wf.completed_at = datetime.now(UTC)

        wf.final_result = state.get("results")

        # Sync tasks
        tasks_dict: dict[str, dict[str, Any]] = state.get("tasks", {})
        existing_tasks = {
            t.id: t
            for t in (
                await db.scalars(
                    select(WorkflowTaskModel).where(WorkflowTaskModel.workflow_id == wf.id)
                )
            ).all()
        }
        completed_count = 0
        for tid, tdata in tasks_dict.items():
            if tdata.get("status") == "completed":
                completed_count += 1
            if tid in existing_tasks:
                row = existing_tasks[tid]
                row.assigned_agent_id = tdata.get("assigned_agent_id")
                row.status = tdata.get("status", row.status)
                row.output_data = tdata.get("output_data")
                row.retry_count = tdata.get("retry_count", 0)
                row.error_message = tdata.get("error_message")
                row.duration_ms = tdata.get("duration_ms")
            else:
                db.add(
                    WorkflowTaskModel(
                        id=tid,
                        workflow_id=wf.id,
                        name=tdata["name"],
                        description=tdata["description"],
                        required_capability=tdata["required_capability"],
                        assigned_agent_id=tdata.get("assigned_agent_id"),
                        input_data=tdata.get("input_data", {}),
                        output_data=tdata.get("output_data"),
                        dependencies=tdata.get("dependencies", []),
                        priority=tdata.get("priority", 1),
                        retry_count=tdata.get("retry_count", 0),
                        status=tdata.get("status", "pending"),
                        error_message=tdata.get("error_message"),
                        duration_ms=tdata.get("duration_ms"),
                    )
                )

        # Update parent project progress
        project = await db.get(ResearchProjectModel, wf.project_id)
        if project:
            total = max(len(tasks_dict), 1)
            project.progress_percent = int((completed_count / total) * 100)
            project.status = wf.status
            project.current_stage = (
                "Awaiting Human Review" if wf.status == "paused" else wf.current_node.replace("_", " ").title()
            )

        # Persist recent events
        for evt in self.event_bus.get_history(wf.id)[-20:]:
            exists = await db.get(WorkflowEventModel, evt.event_id)
            if not exists:
                db.add(
                    WorkflowEventModel(
                        id=evt.event_id,
                        workflow_id=wf.id,
                        research_id=evt.research_id,
                        event_type=evt.event_type.value,
                        payload=evt.payload,
                    )
                )

        await db.commit()

    async def resume_with_decision(
        self,
        db: AsyncSession,
        *,
        workflow_id: str,
        decision: str,
        notes: str | None = None,
        reviewer_id: str | None = None,
        run_in_background: bool = False,
    ) -> ResearchWorkflowModel:
        wf = await db.get(ResearchWorkflowModel, workflow_id)
        if not wf:
            raise NotFoundError(f"Workflow {workflow_id} not found.")

        approval = await db.scalar(
            select(HumanApprovalModel).where(
                HumanApprovalModel.workflow_id == workflow_id,
                HumanApprovalModel.status == "pending",
            )
        )
        if approval:
            approval.status = "approved" if decision == "approve" else "rejected"
            approval.decision_notes = notes
            approval.reviewer_id = reviewer_id
            approval.decided_at = datetime.now(UTC)
            await db.commit()

        cmd: Command[Any] = Command(resume={"decision": decision, "notes": notes})
        if run_in_background:
            task = asyncio.create_task(
                self._execute_graph(workflow_id=workflow_id, resume_command=cmd)
            )
            self._running_tasks[workflow_id] = task
        else:
            await self._execute_graph(workflow_id=workflow_id, resume_command=cmd)
            await db.refresh(wf)
        return wf

    async def cancel_workflow(self, db: AsyncSession, workflow_id: str) -> ResearchWorkflowModel:
        wf = await db.get(ResearchWorkflowModel, workflow_id)
        if not wf:
            raise NotFoundError(f"Workflow {workflow_id} not found.")

        running = self._running_tasks.get(workflow_id)
        if running and not running.done():
            running.cancel()

        wf.status = "paused"
        wf.current_node = "cancelled"
        project = await db.get(ResearchProjectModel, wf.project_id)
        if project:
            project.status = "paused"
            project.current_stage = "Workflow Cancelled"
        await db.commit()
        await db.refresh(wf)

        await self.event_bus.publish(
            WorkflowEvent(
                event_type=WorkflowEventType.WORKFLOW_CANCELLED,
                workflow_id=workflow_id,
                research_id=wf.project_id,
                payload={"status": "paused"},
            )
        )
        return wf


_engine: OrchestrationEngine | None = None


def get_orchestration_engine() -> OrchestrationEngine:
    global _engine
    if _engine is None:
        _engine = OrchestrationEngine()
    return _engine
