from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.models.entities import UserModel
from app.db.session import get_db_session
from app.research_gaps.repositories.gap_repository import GapRepository
from app.research_gaps.schemas.gap import (
    GapCategory,
    GapValidationStatus,
    ResearchGapCandidate,
    ResearchOpportunity,
)
from app.research_gaps.schemas.request import (
    DiscoverGapsRequest,
    UpdateGapValidationRequest,
)
from app.research_gaps.schemas.response import DiscoverGapsResponse, GapListResponse
from app.research_gaps.services.gap_discovery_service import GapDiscoveryService
from app.research_gaps.services.gap_validation_service import GapValidationService

router = APIRouter(tags=["Research Gaps"])


def get_gap_service() -> GapDiscoveryService:
    return GapDiscoveryService()


@router.post("/research-gaps/discover", response_model=DiscoverGapsResponse)
async def discover_research_gaps(
    payload: DiscoverGapsRequest,
    fetch_literature: bool = Query(default=False),
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
    service: GapDiscoveryService = Depends(get_gap_service),
) -> DiscoverGapsResponse:
    return await service.discover(
        db,
        payload,
        owner_id=user.id,
        fetch_literature=fetch_literature,
        persist=True,
    )


@router.get("/research-gaps", response_model=GapListResponse)
async def list_research_gaps(
    research_id: str | None = None,
    category: GapCategory | None = None,
    domain: str | None = None,
    min_confidence: float | None = Query(default=None, ge=0.0, le=100.0),
    min_importance: float | None = Query(default=None, ge=0.0, le=100.0),
    validation_status: GapValidationStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> GapListResponse:
    repo = GapRepository()
    total, gaps = await repo.list_gaps(
        db,
        owner_id=user.id,
        research_id=research_id,
        category=category,
        domain=domain,
        min_confidence=min_confidence,
        min_importance=min_importance,
        validation_status=validation_status,
        page=page,
        page_size=page_size,
    )
    return GapListResponse(total=total, page=page, page_size=page_size, gaps=gaps)


@router.get("/research-gaps/{gap_id}", response_model=ResearchGapCandidate)
async def get_research_gap(
    gap_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ResearchGapCandidate:
    return await GapRepository().get_gap(db, gap_id)


@router.patch("/research-gaps/{gap_id}/validation", response_model=ResearchGapCandidate)
async def update_gap_validation(
    gap_id: str,
    payload: UpdateGapValidationRequest,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
) -> ResearchGapCandidate:
    repo = GapRepository()
    existing = await repo.get_gap(db, gap_id)
    GapValidationService().assert_valid_transition(existing.validation_status, payload.status)
    return await repo.update_validation(
        db,
        gap_id=gap_id,
        status=payload.status,
        explanation=payload.explanation,
        reviewed_by=user.email,
    )


@router.get("/research-gaps/{gap_id}/opportunities", response_model=list[ResearchOpportunity])
async def get_gap_opportunities(
    gap_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> list[ResearchOpportunity]:
    gap = await GapRepository().get_gap(db, gap_id)
    return gap.opportunities
