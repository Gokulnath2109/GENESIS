from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.db.models.entities import ResearchWorkflowModel, UserModel, WorkflowTaskModel
from app.db.session import get_db_session
from app.orchestration.engine import get_orchestration_engine
from app.schemas.api import (
    HumanReviewRequest,
    WorkflowDetailResponse,
    WorkflowTaskResponse,
)

router = APIRouter(tags=["Workflows"])


@router.get("/workflows/{workflow_id}", response_model=WorkflowDetailResponse)
async def get_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> WorkflowDetailResponse:
    wf = await db.get(ResearchWorkflowModel, workflow_id)
    if not wf:
        raise NotFoundError(f"Workflow '{workflow_id}' not found.")
    tasks = (
        await db.scalars(
            select(WorkflowTaskModel)
            .where(WorkflowTaskModel.workflow_id == workflow_id)
            .order_by(WorkflowTaskModel.priority.asc())
        )
    ).all()
    return WorkflowDetailResponse(
        id=wf.id,
        project_id=wf.project_id,
        thread_id=wf.thread_id,
        status=wf.status,
        current_node=wf.current_node,
        planner_type=wf.planner_type,
        error_message=wf.error_message,
        final_result=wf.final_result,
        started_at=wf.started_at,
        completed_at=wf.completed_at,
        tasks=[WorkflowTaskResponse.model_validate(t) for t in tasks],
    )


@router.get("/workflows/{workflow_id}/tasks", response_model=list[WorkflowTaskResponse])
async def get_workflow_tasks(
    workflow_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> list[WorkflowTaskResponse]:
    wf = await db.get(ResearchWorkflowModel, workflow_id)
    if not wf:
        raise NotFoundError(f"Workflow '{workflow_id}' not found.")
    tasks = (
        await db.scalars(
            select(WorkflowTaskModel)
            .where(WorkflowTaskModel.workflow_id == workflow_id)
            .order_by(WorkflowTaskModel.priority.asc())
        )
    ).all()
    return [WorkflowTaskResponse.model_validate(t) for t in tasks]


@router.post("/workflows/{workflow_id}/cancel", response_model=WorkflowDetailResponse)
async def cancel_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> WorkflowDetailResponse:
    engine = get_orchestration_engine()
    wf = await engine.cancel_workflow(db, workflow_id)
    return WorkflowDetailResponse(
        id=wf.id,
        project_id=wf.project_id,
        thread_id=wf.thread_id,
        status=wf.status,
        current_node=wf.current_node,
        planner_type=wf.planner_type,
        error_message=wf.error_message,
        final_result=wf.final_result,
        started_at=wf.started_at,
        completed_at=wf.completed_at,
        tasks=[],
    )


@router.post("/workflows/{workflow_id}/resume", response_model=WorkflowDetailResponse)
async def resume_workflow(
    workflow_id: str,
    payload: HumanReviewRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> WorkflowDetailResponse:
    req = payload or HumanReviewRequest(decision="approve")
    engine = get_orchestration_engine()
    wf = await engine.resume_with_decision(
        db,
        workflow_id=workflow_id,
        decision=req.decision,
        notes=req.notes,
        reviewer_id=user.id,
        run_in_background=True,
    )
    return WorkflowDetailResponse(
        id=wf.id,
        project_id=wf.project_id,
        thread_id=wf.thread_id,
        status=wf.status,
        current_node=wf.current_node,
        planner_type=wf.planner_type,
        error_message=wf.error_message,
        final_result=wf.final_result,
        started_at=wf.started_at,
        completed_at=wf.completed_at,
        tasks=[],
    )
