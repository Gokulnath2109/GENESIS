from unittest.mock import AsyncMock, MagicMock

import pytest

from app.document_intelligence.schemas import (
    DocumentExtractionResult,
    DocumentMetadata,
    ScientificClaim,
    ScientificEntity,
)
from app.knowledge_graph.ingestion.module04_adapter import build_bundle_from_module04
from app.knowledge_graph.ontology import VerificationStatus
from app.knowledge_graph.services.contradiction_candidates import (
    ContradictionCandidateService,
)
from app.knowledge_graph.services.graph_construction import GraphConstructionService
from app.knowledge_graph.services.graph_query import KnowledgeGraphQueryService
from app.knowledge_graph.storage.memory_store import InMemoryGraphStore
from app.knowledge_graph.storage.neo4j_store import Neo4jGraphStore


def _sample_extraction(doc_id: str = "doc-kg-1", negative: bool = False) -> DocumentExtractionResult:
    passage = (
        "Li7La3Zr2O12 did not show ionic conductivity improvement when measured by EIS."
        if negative
        else "Li7La3Zr2O12 was measured by EIS and achieved 1.14 mS/cm."
    )
    return DocumentExtractionResult(
        document_id=doc_id,
        research_id="prj-kg-1",
        metadata=DocumentMetadata(title="Garnet Study", page_count=2),
        entities=[
            ScientificEntity(
                entity_id="E1",
                entity_name="Li7La3Zr2O12",
                entity_type="chemical_compound",
                source_document=doc_id,
                page_number=1,
                source_passage=passage,
            ),
            ScientificEntity(
                entity_id="E2",
                entity_name="EIS",
                entity_type="method",
                source_document=doc_id,
                page_number=1,
                source_passage=passage,
            ),
        ],
        claims=[
            ScientificClaim(
                claim_id=f"C-{doc_id}",
                claim_text=passage,
                claim_type="negative_finding" if negative else "finding",
                document_id=doc_id,
                supporting_passage=passage,
                page_number=1,
                validation_status="verified_quote",
            )
        ],
    )


@pytest.mark.asyncio
async def test_idempotent_graph_construction_query_and_contradictions():
    store = InMemoryGraphStore()
    builder = GraphConstructionService(store)

    bundle_pos = build_bundle_from_module04(_sample_extraction("doc-1", negative=False))
    res1 = await builder.ingest_bundle(bundle_pos)
    assert res1.entities_upserted == 2
    assert res1.assertions_upserted == 1

    # Re-ingesting same document must not duplicate entities or assertions
    res2 = await builder.ingest_bundle(bundle_pos)
    stats = await store.get_statistics()
    assert stats.entity_count == 2
    assert stats.relationship_assertion_count == 1
    assert res2.status == "completed"

    # Ingest opposing claim document
    bundle_neg = build_bundle_from_module04(_sample_extraction("doc-2", negative=True))
    await builder.ingest_bundle(bundle_neg)

    contradictions = await ContradictionCandidateService(store).find_candidates(research_id="prj-kg-1")
    assert len(contradictions) == 1
    assert contradictions[0].requires_human_review is True

    # React Flow projection
    rf = await KnowledgeGraphQueryService(store).get_reactflow_graph(research_id="prj-kg-1")
    assert rf.module_available is True
    assert len(rf.nodes) == 2
    assert rf.edges[0].verification_status == VerificationStatus.EVIDENCE_SUPPORTED.value


@pytest.mark.asyncio
async def test_neo4j_store_mocked_driver_constraints_and_transactions():
    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=None)
    mock_session.run = AsyncMock()
    mock_session.execute_write = AsyncMock()

    mock_driver = MagicMock()
    mock_driver.verify_connectivity = AsyncMock(return_value=None)
    mock_driver.session = MagicMock(return_value=mock_session)
    mock_driver.close = AsyncMock()

    neo = Neo4jGraphStore(
        uri="bolt://localhost:7687",
        username="neo4j",
        password="dev",
        driver=mock_driver,
    )
    assert await neo.verify_connectivity() is True
    await neo.create_constraints()
    assert mock_session.run.call_count >= 6
    await neo.close()
    mock_driver.close.assert_awaited_once()
