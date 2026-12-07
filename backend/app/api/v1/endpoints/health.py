from fastapi import APIRouter

from app.core.config import get_settings
from app.db.session import check_database_health
from app.orchestration.engine import get_orchestration_engine
from app.schemas.api import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    db_ok = await check_database_health()
    engine = get_orchestration_engine()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database_connected=db_ok,
        orchestration_ready=engine.graph is not None,
        mock_agent_mode=settings.mock_agent_mode,
        environment=settings.app_env,
    )
