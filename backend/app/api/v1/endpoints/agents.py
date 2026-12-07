from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import get_agent_registry
from app.agents.schemas import AgentMetadata
from app.api.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.db.models.entities import (
    ResearchProjectModel,
    ResearchWorkflowModel,
    UserModel,
    WorkflowTaskModel,
)
from app.db.session import get_db_session
from app.orchestration.engine import get_orchestration_engine
from app.schemas.api import (
    AgentWorkflowEdgeResponse,
    AgentWorkflowNodeResponse,
    AgentWorkflowResponse,
    HumanReviewRequest,
)

router = APIRouter(tags=["Agents"])


def _map_task_status_to_module01(status: str) -> str:
    if status == "requires_review":
        return "requires_human_review"
    if status in ("pending", "queued", "blocked", "skipped"):
        return "waiting"
    return status


@router.get("/agents", response_model=list[AgentMetadata])
async def list_registered_agents(
    _: UserModel = Depends(get_current_user),
) -> list[AgentMetadata]:
    return get_agent_registry().list_all()


@router.get("/agents/{agent_id}", response_model=AgentMetadata)
async def get_agent_details(
    agent_id: str,
    _: UserModel = Depends(get_current_user),
) -> AgentMetadata:
    reg = get_agent_registry().get(agent_id)
    if not reg:
        raise NotFoundError(f"Agent '{agent_id}' is not registered.")
    return reg.metadata


@router.get("/projects/{project_id}/agents/workflow", response_model=AgentWorkflowResponse)
async def get_project_agent_workflow(
    project_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> AgentWorkflowResponse:
    project = await db.get(ResearchProjectModel, project_id)
    if not project:
        raise NotFoundError(f"Research project '{project_id}' not found.")

    latest_wf = await db.scalar(
        select(ResearchWorkflowModel)
        .where(ResearchWorkflowModel.project_id == project_id)
        .order_by(ResearchWorkflowModel.created_at.desc())
    )

    nodes: list[AgentWorkflowNodeResponse] = []
    edges: list[AgentWorkflowEdgeResponse] = []
    registry = get_agent_registry()

    if latest_wf:
        tasks = (
            await db.scalars(
                select(WorkflowTaskModel)
                .where(WorkflowTaskModel.workflow_id == latest_wf.id)
                .order_by(WorkflowTaskModel.priority.asc())
            )
        ).all()

        for idx, t in enumerate(tasks):
            reg = registry.get(t.assigned_agent_id) if t.assigned_agent_id else None
            agent_name = reg.metadata.name if reg else (t.assigned_agent_id or "Unassigned")
            agent_role = reg.metadata.agent_type if reg else t.required_capability
            nodes.append(
                AgentWorkflowNodeResponse(
                    id=t.id,
                    project_id=project_id,
                    name=agent_name,
                    role=agent_role,
                    responsibility=t.description,
                    current_task=t.name,
                    status=_map_task_status_to_module01(t.status),
                    dependencies=list(t.dependencies or []),
                    started_at=t.started_at.isoformat() if t.started_at else None,
                    completed_at=t.completed_at.isoformat() if t.completed_at else None,
                    duration_ms=t.duration_ms,
                    input_summary=f"Capability: {t.required_capability}",
                    output_summary=(t.output_data or {}).get("summary") if t.output_data else None,
                    error_message=t.error_message,
                    position={"x": 80 + (idx % 4) * 300, "y": 80 + (idx // 4) * 180},
                )
            )
            for dep in t.dependencies or []:
                edges.append(
                    AgentWorkflowEdgeResponse(
                        id=f"e-{dep}-{t.id}",
                        source=dep,
                        target=t.id,
                    )
                )

    return AgentWorkflowResponse(
        project_id=project.id,
        project_title=project.title,
        workflow_status=latest_wf.status if latest_wf else project.status,
        nodes=nodes,
        edges=edges,
        last_updated_at=datetime.now(UTC).isoformat(),
    )


@router.post("/projects/{project_id}/agents/{agent_id}/review")
async def submit_agent_review(
    project_id: str,
    agent_id: str,
    payload: HumanReviewRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> dict[str, str]:
    wf = await db.scalar(
        select(ResearchWorkflowModel)
        .where(ResearchWorkflowModel.project_id == project_id)
        .order_by(ResearchWorkflowModel.created_at.desc())
    )
    if not wf:
        raise NotFoundError(f"No workflow found for project '{project_id}'.")

    engine = get_orchestration_engine()
    updated = await engine.resume_with_decision(
        db,
        workflow_id=wf.id,
        decision=payload.decision,
        notes=payload.notes,
        reviewer_id=user.id,
        run_in_background=True,
    )
    return {"workflowId": updated.id, "agentId": agent_id, "status": updated.status}
