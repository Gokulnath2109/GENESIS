from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.models.entities import HumanApprovalModel, UserModel
from app.db.session import get_db_session
from app.orchestration.engine import get_orchestration_engine
from app.schemas.api import HumanReviewRequest

router = APIRouter(tags=["Human Approvals"])


@router.get("/approvals/pending")
async def list_pending_approvals(
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> list[dict[str, Any]]:
    rows = (
        await db.scalars(
            select(HumanApprovalModel)
            .where(HumanApprovalModel.status == "pending")
            .order_by(HumanApprovalModel.created_at.desc())
        )
    ).all()
    return [
        {
            "id": r.id,
            "workflowId": r.workflow_id,
            "taskId": r.task_id,
            "agentId": r.agent_id,
            "reason": r.reason,
            "status": r.status,
            "createdAt": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/approvals/{workflow_id}/decision")
async def submit_approval_decision(
    workflow_id: str,
    payload: HumanReviewRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> dict[str, str]:
    engine = get_orchestration_engine()
    wf = await engine.resume_with_decision(
        db,
        workflow_id=workflow_id,
        decision=payload.decision,
        notes=payload.notes,
        reviewer_id=user.id,
        run_in_background=False,
    )
    return {"workflowId": wf.id, "status": wf.status}
