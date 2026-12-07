from fastapi import APIRouter

from app.api.v1.endpoints import (
    agents,
    approvals,
    auth,
    events,
    health,
    research,
    workflows,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(research.router)
api_v1_router.include_router(workflows.router)
api_v1_router.include_router(agents.router)
api_v1_router.include_router(approvals.router)
api_v1_router.include_router(events.router)
