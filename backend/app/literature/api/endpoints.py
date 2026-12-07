from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.db.models.entities import ResearchProjectModel, UserModel
from app.db.session import get_db_session
from app.literature.schemas import (
    LiteratureSearchRequest,
    LiteratureSearchResponse,
    Paper,
    ProviderHealthInfo,
)
from app.literature.search_service import (
    LiteratureSearchService,
    get_literature_search_service,
)

router = APIRouter(tags=["Scientific Literature"])

# Project-scoped retrieved paper store (compatible with test & dev runs without schema bloat)
_project_literature_store: dict[str, list[Paper]] = defaultdict(list)


def get_search_service() -> LiteratureSearchService:
    return get_literature_search_service()


@router.post("/literature/search", response_model=LiteratureSearchResponse)
async def search_literature(
    payload: LiteratureSearchRequest,
    _: UserModel = Depends(get_current_user),
    service: LiteratureSearchService = Depends(get_search_service),
) -> LiteratureSearchResponse:
    return await service.search(payload)


@router.get("/literature/papers/{paper_id:path}", response_model=Paper)
async def get_paper_by_id(
    paper_id: str,
    _: UserModel = Depends(get_current_user),
    service: LiteratureSearchService = Depends(get_search_service),
) -> Paper:
    paper = await service.get_paper(paper_id)
    if not paper:
        raise NotFoundError(f"Publication '{paper_id}' not found across configured providers.")
    return paper


@router.get("/literature/providers")
async def list_literature_providers(
    _: UserModel = Depends(get_current_user),
    service: LiteratureSearchService = Depends(get_search_service),
) -> list[dict[str, str]]:
    return [
        {"provider": name, "status": "configured"}
        for name in service.list_provider_names()
    ]


@router.get("/literature/providers/health", response_model=list[ProviderHealthInfo])
async def check_literature_providers_health(
    _: UserModel = Depends(get_current_user),
    service: LiteratureSearchService = Depends(get_search_service),
) -> list[ProviderHealthInfo]:
    return await service.check_providers_health()


@router.get("/research/{research_id}/literature", response_model=list[Paper])
async def get_research_literature(
    research_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> list[Paper]:
    project = await db.get(ResearchProjectModel, research_id)
    if not project:
        raise NotFoundError(f"Research project '{research_id}' not found.")
    return list(_project_literature_store.get(research_id, []))


@router.post("/research/{research_id}/literature/search", response_model=LiteratureSearchResponse)
async def search_research_literature(
    research_id: str,
    payload: LiteratureSearchRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: LiteratureSearchService = Depends(get_search_service),
) -> LiteratureSearchResponse:
    project = await db.get(ResearchProjectModel, research_id)
    if not project:
        raise NotFoundError(f"Research project '{research_id}' not found.")

    req = payload or LiteratureSearchRequest(
        query=project.research_question,
        keywords=list(project.keywords or []),
        domain=project.domain,
    )
    response = await service.search(req)
    _project_literature_store[research_id] = response.papers
    return response
