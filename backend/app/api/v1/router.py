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
from app.document_intelligence.api.endpoints import router as document_router
from app.experiment_design.api.routes import router as experiment_design_router
from app.hypothesis_generation.api.routes import router as hypothesis_router
from app.knowledge_graph.api.endpoints import router as knowledge_router
from app.literature.api.endpoints import router as literature_router
from app.research_gaps.api.routes import router as research_gaps_router
from app.scientific_criticism.api.routes import router as scientific_criticism_router
from app.scientific_reasoning.api.routes import router as scientific_reasoning_router
from app.scientific_reporting.api.routes import router as scientific_reporting_router
from app.scientific_simulation.api.routes import router as scientific_simulation_router
from app.scientific_validation.api.routes import router as scientific_validation_router

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(research.router)
api_v1_router.include_router(workflows.router)
api_v1_router.include_router(agents.router)
api_v1_router.include_router(approvals.router)
api_v1_router.include_router(events.router)
api_v1_router.include_router(literature_router)
api_v1_router.include_router(document_router)
api_v1_router.include_router(knowledge_router)
api_v1_router.include_router(research_gaps_router)
api_v1_router.include_router(hypothesis_router)
api_v1_router.include_router(scientific_reasoning_router)
api_v1_router.include_router(experiment_design_router)
api_v1_router.include_router(scientific_simulation_router)
api_v1_router.include_router(scientific_criticism_router)
api_v1_router.include_router(scientific_validation_router)
api_v1_router.include_router(scientific_reporting_router)
