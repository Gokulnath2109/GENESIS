import uuid

from app.knowledge_graph.extraction.relationship_extractor import (
    RelationshipExtractionService,
)
from app.knowledge_graph.normalization.entity_normalizer import (
    EntityNormalizationService,
)
from app.knowledge_graph.normalization.entity_resolver import EntityResolutionService
from app.knowledge_graph.ontology import map_module04_entity_type
from app.knowledge_graph.schemas import (
    GraphClaimNode,
    GraphEntityNode,
    GraphIngestionResult,
    KnowledgeIngestionBundle,
)
from app.knowledge_graph.storage.base import GraphStore


class GraphConstructionService:
    """Idempotent batch ingestion of Module 03/04 bundles into the Knowledge Graph."""

    def __init__(
        self,
        store: GraphStore,
        *,
        normalizer: EntityNormalizationService | None = None,
        resolver: EntityResolutionService | None = None,
        rel_extractor: RelationshipExtractionService | None = None,
    ) -> None:
        self.store = store
        self.normalizer = normalizer or EntityNormalizationService()
        self.resolver = resolver or EntityResolutionService()
        self.rel_extractor = rel_extractor or RelationshipExtractionService()

    async def ingest_bundle(self, bundle: KnowledgeIngestionBundle) -> GraphIngestionResult:
        ingestion_id = str(uuid.uuid4())
        doc = bundle.document
        paper_id = bundle.paper.paper_id if bundle.paper else doc.source_paper_id

        if bundle.paper:
            await self.store.upsert_papers([bundle.paper])
        await self.store.upsert_documents([doc])

        existing_entities = await self.store.search_entities(limit=500)

        resolved_entities: dict[str, GraphEntityNode] = {}
        for raw_ent in bundle.entities:
            name = str(raw_ent.get("entity_name") or "").strip()
            if not name:
                continue
            category = map_module04_entity_type(str(raw_ent.get("entity_type") or "other"))
            candidate = self.normalizer.build_entity_node(
                raw_name=name,
                entity_type=category,
                document_id=doc.document_id,
                research_id=bundle.research_id,
                paper_id=paper_id,
                extraction_method=str(raw_ent.get("extraction_method") or "rule_based"),
            )
            resolved, _ = self.resolver.resolve(candidate, existing_entities)
            # Merge provenance from candidate onto resolved entity
            merged = resolved.model_copy(
                update={
                    "source_document_ids": list(
                        dict.fromkeys([*resolved.source_document_ids, doc.document_id])
                    ),
                    "source_paper_ids": list(
                        dict.fromkeys([*resolved.source_paper_ids, *([paper_id] if paper_id else [])])
                    ),
                    "research_ids": list(
                        dict.fromkeys([*resolved.research_ids, *([bundle.research_id] if bundle.research_id else [])])
                    ),
                }
            )
            resolved_entities[merged.entity_id] = merged

        entity_list = list(resolved_entities.values())
        await self.store.upsert_entities(entity_list)

        claim_nodes = [
            GraphClaimNode(
                claim_id=str(c["claim_id"]),
                claim_text=str(c["claim_text"]),
                claim_type=str(c.get("claim_type", "finding")),
                document_id=doc.document_id,
                research_id=bundle.research_id,
                page_number=int(c.get("page_number", 1)),
                section_name=c.get("section_name"),
                validation_status=str(c.get("validation_status", "verified_quote")),
            )
            for c in bundle.claims
            if c.get("claim_id") and c.get("claim_text")
        ]
        await self.store.upsert_claims(claim_nodes)
        await self.store.upsert_evidence(bundle.evidence_passages)

        assertions = self.rel_extractor.extract_from_passages(
            entities=entity_list,
            passages=bundle.evidence_passages,
            document_id=doc.document_id,
            research_id=bundle.research_id,
        )
        await self.store.upsert_relationship_assertions(assertions)

        return GraphIngestionResult(
            ingestion_id=ingestion_id,
            document_id=doc.document_id,
            research_id=bundle.research_id,
            status="completed",
            entities_upserted=len(entity_list),
            claims_upserted=len(claim_nodes),
            evidence_upserted=len(bundle.evidence_passages),
            assertions_upserted=len(assertions),
        )
