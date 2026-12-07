import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.communication.event_bus import get_event_bus
from app.communication.sse import format_sse_data
from app.db.models.entities import ResearchWorkflowModel, UserModel
from app.db.session import get_db_session

router = APIRouter(tags=["Events"])


@router.get("/workflows/{workflow_id}/events")
async def stream_workflow_events(
    workflow_id: str,
    request: Request,
    _: UserModel | None = Depends(get_optional_user),
) -> StreamingResponse:
    event_bus = get_event_bus()

    async def event_generator() -> AsyncIterator[str]:
        # Replay existing history first
        for evt in event_bus.get_history(workflow_id):
            yield format_sse_data(evt.model_dump(mode="json"), event_name=evt.event_type.value)

        async for evt in event_bus.subscribe(workflow_id):
            if await request.is_disconnected():
                break
            yield format_sse_data(evt.model_dump(mode="json"), event_name=evt.event_type.value)
            await asyncio.sleep(0)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@router.get("/projects/{project_id}/agents/stream")
async def stream_project_agent_events(
    project_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel | None = Depends(get_optional_user),
) -> StreamingResponse:
    """Module 01-compatible SSE endpoint for live Agent Monitor updates."""
    wf = await db.scalar(
        select(ResearchWorkflowModel)
        .where(ResearchWorkflowModel.project_id == project_id)
        .order_by(ResearchWorkflowModel.created_at.desc())
    )
    event_bus = get_event_bus()

    async def event_generator() -> AsyncIterator[str]:
        if not wf:
            yield format_sse_data({"projectId": project_id, "status": "idle"})
            return
        async for evt in event_bus.subscribe(wf.id):
            if await request.is_disconnected():
                break
            yield format_sse_data(evt.model_dump(mode="json"))

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
