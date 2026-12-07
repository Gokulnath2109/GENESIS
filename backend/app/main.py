from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.db.session import create_all_tables


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.debug)
    logger = get_logger("main")
    if settings.app_env in ("development", "test") and settings.database_url.startswith("sqlite"):
        await create_all_tables()
    logger.info("GENESIS Module 02 Orchestration Engine started (env=%s)", settings.app_env)
    yield
    if settings.graph_backend == "neo4j":
        from app.knowledge_graph.storage import get_graph_store

        await get_graph_store().close()
    logger.info("GENESIS Module 02 Orchestration Engine shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="PROJECT GENESIS — Module 02 Central Orchestration Engine",
        version="0.2.0",
        description="Multi-agent scientific discovery orchestration backend powered by FastAPI and LangGraph.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def enforce_request_size_limit(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > settings.max_request_body_bytes:
            return JSONResponse(
                status_code=413,
                content={"code": "PAYLOAD_TOO_LARGE", "detail": "Request payload exceeds limit."},
            )
        return await call_next(request)

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
