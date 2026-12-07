from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.models.entities import (
    ResearchDocumentModel,
    ResearchProjectModel,
    UserModel,
)
from app.db.session import get_db_session
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
    get_document_intelligence_service,
)
from app.knowledge_graph.ingestion.module04_adapter import build_bundle_from_module04
from app.knowledge_graph.ontology import VerificationStatus
from app.knowledge_graph.schemas import (
    ContradictionCandidate,
    EntityMergeRecord,
    EntityMergeRequest,
    EvidencePassageNode,
    GraphEntityNode,
    GraphIngestionResult,
    GraphStatistics,
    KnowledgeSearchRequest,
    ReactFlowKnowledgeGraphResponse,
    RelationshipAssertion,
)
from app.knowledge_graph.services.contradiction_candidates import (
    ContradictionCandidateService,
)
from app.knowledge_graph.services.graph_construction import GraphConstructionService
from app.knowledge_graph.services.graph_query import KnowledgeGraphQueryService
from app.knowledge_graph.storage import get_graph_store
from app.knowledge_graph.storage.base import GraphStore

router = APIRouter(tags=["Scientific Knowledge Graph"])

_ingestion_records: dict[str, GraphIngestionResult] = {}


def get_kg_store() -> GraphStore:
    return get_graph_store()


def get_kg_doc_service() -> DocumentIntelligenceService:
    return get_document_intelligence_service()


async def _verify_project_access(
    db: AsyncSession, project_id: str, user: UserModel
) -> ResearchProjectModel:
    project = await db.get(ResearchProjectModel, project_id)
    if not project:
        raise NotFoundError(f"Research project '{project_id}' not found.")
    if project.owner_id and project.owner_id != user.id and user.role != "admin":
        raise ForbiddenError("You do not have access to this research project.")
    return project


@router.post(
    "/knowledge/ingest/documents/{document_id}",
    response_model=GraphIngestionResult,
    status_code=status.HTTP_202_ACCEPTED,
)
async def ingest_document_into_graph(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
    doc_service: DocumentIntelligenceService = Depends(get_kg_doc_service),
) -> GraphIngestionResult:
    extraction = await doc_service.get_extraction_result(db, document_id)
    bundle = build_bundle_from_module04(extraction)
    result = await GraphConstructionService(store).ingest_bundle(bundle)
    _ingestion_records[result.ingestion_id] = result
    return result


@router.post(
    "/research/{research_id}/knowledge/ingest",
    response_model=list[GraphIngestionResult],
    status_code=status.HTTP_202_ACCEPTED,
)
async def ingest_research_documents(
    research_id: str,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
    doc_service: DocumentIntelligenceService = Depends(get_kg_doc_service),
) -> list[GraphIngestionResult]:
    await _verify_project_access(db, research_id, user)
    docs = (
        await db.scalars(
            select(ResearchDocumentModel).where(
                ResearchDocumentModel.project_id == research_id,
                ResearchDocumentModel.status == "processed",
            )
        )
    ).all()
    results: list[GraphIngestionResult] = []
    builder = GraphConstructionService(store)
    for d in docs:
        extraction = await doc_service.get_extraction_result(db, d.id)
        bundle = build_bundle_from_module04(extraction, research_id=research_id)
        res = await builder.ingest_bundle(bundle)
        _ingestion_records[res.ingestion_id] = res
        results.append(res)
    return results


@router.get("/knowledge/ingestion/{ingestion_id}", response_model=GraphIngestionResult)
async def get_ingestion_status(
    ingestion_id: str,
    _: UserModel = Depends(get_current_user),
) -> GraphIngestionResult:
    res = _ingestion_records.get(ingestion_id)
    if not res:
        raise NotFoundError(f"Ingestion '{ingestion_id}' not found.")
    return res


@router.get("/knowledge/entities", response_model=list[GraphEntityNode])
async def list_or_search_entities(
    q: str = "",
    entity_type: str | None = None,
    research_id: str | None = None,
    limit: int = 50,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[GraphEntityNode]:
    return await store.search_entities(
        query=q, entity_type=entity_type, research_id=research_id, limit=min(limit, 200)
    )


@router.get("/knowledge/entities/{entity_id}")
async def get_entity_details(
    entity_id: str,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> dict[str, Any]:
    details = await store.get_entity_details(entity_id)
    if not details:
        raise NotFoundError(f"Entity '{entity_id}' not found.")
    return details


@router.get(
    "/knowledge/entities/{entity_id}/relationships",
    response_model=list[RelationshipAssertion],
)
async def get_entity_relationships(
    entity_id: str,
    max_hops: int = 1,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[RelationshipAssertion]:
    return await store.get_entity_relationships(entity_id, max_hops=min(max_hops, 2))


@router.get(
    "/knowledge/entities/{entity_id}/evidence",
    response_model=list[EvidencePassageNode],
)
async def get_entity_evidence(
    entity_id: str,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[EvidencePassageNode]:
    return await store.get_entity_evidence(entity_id)


@router.get("/knowledge/graph", response_model=ReactFlowKnowledgeGraphResponse)
async def get_knowledge_graph(
    project_id: str | None = None,
    max_hops: int = 2,
    max_nodes: int = 200,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> ReactFlowKnowledgeGraphResponse:
    return await KnowledgeGraphQueryService(store).get_reactflow_graph(
        research_id=project_id, max_hops=max_hops, max_nodes=max_nodes
    )


@router.get(
    "/research/{research_id}/knowledge/graph",
    response_model=ReactFlowKnowledgeGraphResponse,
)
async def get_research_knowledge_graph(
    research_id: str,
    max_hops: int = 2,
    max_nodes: int = 200,
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> ReactFlowKnowledgeGraphResponse:
    await _verify_project_access(db, research_id, user)
    return await KnowledgeGraphQueryService(store).get_reactflow_graph(
        research_id=research_id, max_hops=max_hops, max_nodes=max_nodes
    )


@router.get("/knowledge/graph/statistics", response_model=GraphStatistics)
async def get_graph_statistics(
    research_id: str | None = None,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> GraphStatistics:
    return await store.get_statistics(research_id=research_id)


@router.get("/knowledge/graph/related", response_model=list[RelationshipAssertion])
async def get_related_entities(
    entity_id: str,
    max_hops: int = 2,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[RelationshipAssertion]:
    return await store.get_entity_relationships(entity_id, max_hops=min(max_hops, 2))


@router.post("/knowledge/search", response_model=list[GraphEntityNode])
async def search_knowledge_graph(
    payload: KnowledgeSearchRequest,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[GraphEntityNode]:
    return await store.search_entities(
        query=payload.query,
        entity_type=payload.entity_type,
        research_id=payload.research_id,
        limit=payload.limit,
    )


@router.get("/knowledge/relationships/review", response_model=list[RelationshipAssertion])
async def list_relationships_for_review(
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[RelationshipAssertion]:
    return await store.list_review_assertions()


@router.post("/knowledge/relationships/{assertion_id}/verify", response_model=RelationshipAssertion)
async def verify_relationship(
    assertion_id: str,
    notes: str | None = None,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> RelationshipAssertion:
    updated = await store.update_assertion_status(
        assertion_id, VerificationStatus.HUMAN_VERIFIED, notes=notes
    )
    if not updated:
        raise NotFoundError(f"Relationship assertion '{assertion_id}' not found.")
    return updated


@router.post("/knowledge/relationships/{assertion_id}/reject", response_model=RelationshipAssertion)
async def reject_relationship(
    assertion_id: str,
    notes: str | None = None,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> RelationshipAssertion:
    updated = await store.update_assertion_status(
        assertion_id, VerificationStatus.REJECTED, notes=notes
    )
    if not updated:
        raise NotFoundError(f"Relationship assertion '{assertion_id}' not found.")
    return updated


@router.post("/knowledge/entities/merge", response_model=EntityMergeRecord)
async def merge_entities(
    payload: EntityMergeRequest,
    user: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> EntityMergeRecord:
    return await store.merge_entities(
        source_entity_id=payload.source_entity_id,
        target_entity_id=payload.target_entity_id,
        reason=payload.reason,
        merged_by=user.email,
    )


@router.get("/knowledge/contradictions", response_model=list[ContradictionCandidate])
async def list_contradiction_candidates(
    research_id: str | None = None,
    _: UserModel = Depends(get_current_user),
    store: GraphStore = Depends(get_kg_store),
) -> list[ContradictionCandidate]:
    return await ContradictionCandidateService(store).find_candidates(research_id=research_id)
