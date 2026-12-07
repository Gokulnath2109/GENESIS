from typing import Any

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.models.entities import (
    ResearchProjectModel,
    ResearchWorkflowModel,
    UserModel,
    WorkflowTaskModel,
)
from app.db.session import get_db_session
from app.orchestration.engine import get_orchestration_engine
from app.schemas.api import (
    CreateResearchProjectRequest,
    ResearchProjectResponse,
    StartWorkflowRequest,
    UpdateResearchProjectRequest,
    WorkflowStartResponse,
)

router = APIRouter(tags=["Research & Workflows"])


def _to_project_response(p: ResearchProjectModel, active_agents: int = 0) -> ResearchProjectResponse:
    return ResearchProjectResponse(
        id=p.id,
        title=p.title,
        research_question=p.research_question,
        domain=p.domain,
        objectives=list(p.objectives or []),
        description=p.description,
        keywords=list(p.keywords or []),
        constraints=p.constraints,
        preferred_datasets=list(p.preferred_datasets or []),
        additional_instructions=p.additional_instructions,
        status=p.status,
        current_stage=p.current_stage,
        progress_percent=p.progress_percent,
        document_count=p.document_count,
        active_agent_count=active_agents,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


async def _get_owned_project(
    db: AsyncSession, project_id: str, user: UserModel
) -> ResearchProjectModel:
    project = await db.get(ResearchProjectModel, project_id)
    if not project:
        raise NotFoundError(f"Research project '{project_id}' not found.")
    if project.owner_id and project.owner_id != user.id and user.role != "admin":
        raise ForbiddenError("You do not have access to this research project.")
    return project


@router.get("/dashboard/overview")
async def dashboard_overview(
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> dict[str, Any]:
    projects = (
        await db.scalars(
            select(ResearchProjectModel)
            .where(ResearchProjectModel.owner_id == user.id)
            .order_by(ResearchProjectModel.updated_at.desc())
        )
    ).all()

    completed_tasks = (
        await db.scalar(
            select(func.count(WorkflowTaskModel.id)).where(
                WorkflowTaskModel.status == "completed"
            )
        )
        or 0
    )

    return {
        "totalProjects": len(projects),
        "activeProjects": sum(1 for p in projects if p.status == "running"),
        "completedTasks": completed_tasks,
        "totalReports": 0,
        "recentProjects": [_to_project_response(p).model_dump(by_alias=True) for p in projects[:5]],
        "recentActivity": [],
        "recentReports": [],
        "workflowAnalytics": [],
        "agentSummary": {
            "running": 0,
            "waiting": 0,
            "completed": completed_tasks,
            "failed": 0,
            "requiresHumanReview": 0,
        },
    }


@router.get("/projects", response_model=list[ResearchProjectResponse])
async def list_projects(
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> list[ResearchProjectResponse]:
    rows = (
        await db.scalars(
            select(ResearchProjectModel)
            .where(ResearchProjectModel.owner_id == user.id)
            .order_by(ResearchProjectModel.updated_at.desc())
        )
    ).all()
    return [_to_project_response(p) for p in rows]


@router.post("/projects", response_model=ResearchProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: CreateResearchProjectRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> ResearchProjectResponse:
    project = ResearchProjectModel(
        owner_id=user.id,
        title=payload.title,
        research_question=payload.research_question,
        domain=payload.domain,
        objectives=payload.objectives,
        description=payload.description,
        keywords=payload.keywords,
        constraints=payload.constraints,
        preferred_datasets=payload.preferred_datasets,
        additional_instructions=payload.additional_instructions,
        status="draft",
        current_stage="Draft Saved",
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)

    if payload.start_immediately:
        engine = get_orchestration_engine()
        await engine.start_workflow(db, project=project, run_in_background=True)
        await db.refresh(project)

    return _to_project_response(project)


@router.get("/projects/{project_id}", response_model=ResearchProjectResponse)
async def get_project(
    project_id: str,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> ResearchProjectResponse:
    project = await _get_owned_project(db, project_id, user)
    return _to_project_response(project)


@router.patch("/projects/{project_id}", response_model=ResearchProjectResponse)
async def update_project(
    project_id: str,
    payload: UpdateResearchProjectRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> ResearchProjectResponse:
    project = await _get_owned_project(db, project_id, user)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, val)
    await db.commit()
    await db.refresh(project)
    return _to_project_response(project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> Response:
    project = await _get_owned_project(db, project_id, user)
    await db.delete(project)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/projects/{project_id}/workflow/start",
    response_model=WorkflowStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_project_workflow(
    project_id: str,
    payload: StartWorkflowRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> WorkflowStartResponse:
    project = await _get_owned_project(db, project_id, user)
    req = payload or StartWorkflowRequest()
    engine = get_orchestration_engine()
    wf: ResearchWorkflowModel = await engine.start_workflow(
        db,
        project=project,
        idempotency_key=req.idempotency_key,
        parameters=req.parameters,
        run_in_background=True,
    )
    return WorkflowStartResponse(
        workflow_id=wf.id,
        project_id=wf.project_id,
        thread_id=wf.thread_id,
        status=wf.status,
        planner_type=wf.planner_type,
    )
