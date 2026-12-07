import uuid
from datetime import UTC, datetime
from typing import Any

from neo4j import AsyncDriver, AsyncGraphDatabase

from app.core.exceptions import NotFoundError
from app.knowledge_graph.exceptions import GraphBackendUnavailableError
from app.knowledge_graph.ontology import (
    EntityCategory,
    ScientificPredicate,
    VerificationStatus,
)
from app.knowledge_graph.schemas import (
    EntityMergeRecord,
    EvidencePassageNode,
    GraphClaimNode,
    GraphDocumentNode,
    GraphEntityNode,
    GraphPaperNode,
    GraphStatistics,
    RelationshipAssertion,
)
from app.knowledge_graph.storage.base import GraphStore


class Neo4jGraphStore(GraphStore):
    """
    Persistent Neo4j Community Edition GraphStore using the official
    asynchronous Neo4j Python Driver (`AsyncGraphDatabase`).
    """

    backend_name = "neo4j"
    persistent = True

    def __init__(
        self,
        *,
        uri: str,
        username: str,
        password: str,
        database: str = "neo4j",
        driver: AsyncDriver | None = None,
    ) -> None:
        self.uri = uri
        self.username = username
        self.password = password
        self.database = database
        self._driver: AsyncDriver | None = driver

    async def connect(self) -> None:
        if self._driver is None:
            self._driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.username, self.password),
            )

    def _require_driver(self) -> AsyncDriver:
        if self._driver is None:
            raise GraphBackendUnavailableError("Neo4j driver is not connected.")
        return self._driver

    async def verify_connectivity(self) -> bool:
        try:
            await self.connect()
            driver = self._require_driver()
            await driver.verify_connectivity()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._driver is not None:
            await self._driver.close()
            self._driver = None

    async def create_constraints(self) -> None:
        driver = self._require_driver()
        statements = [
            "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:ScientificEntity) REQUIRE e.entity_id IS UNIQUE",
            "CREATE CONSTRAINT paper_id_unique IF NOT EXISTS FOR (p:ResearchPaper) REQUIRE p.paper_id IS UNIQUE",
            "CREATE CONSTRAINT doc_id_unique IF NOT EXISTS FOR (d:ScientificDocument) REQUIRE d.document_id IS UNIQUE",
            "CREATE CONSTRAINT claim_id_unique IF NOT EXISTS FOR (c:ScientificClaim) REQUIRE c.claim_id IS UNIQUE",
            "CREATE CONSTRAINT evidence_id_unique IF NOT EXISTS FOR (ev:EvidencePassage) REQUIRE ev.evidence_id IS UNIQUE",
            "CREATE CONSTRAINT assertion_id_unique IF NOT EXISTS FOR (a:RelationshipAssertion) REQUIRE a.assertion_id IS UNIQUE",
            "CREATE INDEX entity_norm_idx IF NOT EXISTS FOR (e:ScientificEntity) ON (e.normalized_search_name)",
        ]
        async with driver.session(database=self.database) as session:
            for stmt in statements:
                await session.run(stmt)

    async def upsert_entities(self, entities: list[GraphEntityNode]) -> int:
        if not entities:
            return 0
        driver = self._require_driver()
        rows = [
            {
                "entity_id": e.entity_id,
                "original_name": e.original_name,
                "canonical_name": e.canonical_name,
                "normalized_search_name": e.normalized_search_name,
                "entity_type": e.entity_type.value,
                "aliases": e.aliases,
                "source_document_ids": e.source_document_ids,
                "source_paper_ids": e.source_paper_ids,
                "research_ids": e.research_ids,
                "extraction_method": e.extraction_method,
            }
            for e in entities
        ]

        async def _tx(tx, batch):
            await tx.run(
                """
                UNWIND $batch AS row
                MERGE (e:ScientificEntity {entity_id: row.entity_id})
                ON CREATE SET
                    e.original_name = row.original_name,
                    e.canonical_name = row.canonical_name,
                    e.normalized_search_name = row.normalized_search_name,
                    e.entity_type = row.entity_type,
                    e.aliases = row.aliases,
                    e.source_document_ids = row.source_document_ids,
                    e.source_paper_ids = row.source_paper_ids,
                    e.research_ids = row.research_ids,
                    e.extraction_method = row.extraction_method,
                    e.created_at = datetime()
                ON MATCH SET
                    e.updated_at = datetime(),
                    e.aliases = row.aliases
                """,
                batch=batch,
            )

        async with driver.session(database=self.database) as session:
            await session.execute_write(_tx, rows)
        return len(rows)

    async def upsert_papers(self, papers: list[GraphPaperNode]) -> int:
        if not papers:
            return 0
        driver = self._require_driver()
        rows = [p.model_dump(mode="json") for p in papers]

        async def _tx(tx, batch):
            await tx.run(
                """
                UNWIND $batch AS row
                MERGE (p:ResearchPaper {paper_id: row.paper_id})
                SET p.title = row.title, p.doi = row.doi, p.arxiv_id = row.arxiv_id,
                    p.publication_year = row.publication_year, p.venue = row.venue
                """,
                batch=batch,
            )

        async with driver.session(database=self.database) as session:
            await session.execute_write(_tx, rows)
        return len(rows)

    async def upsert_documents(self, documents: list[GraphDocumentNode]) -> int:
        if not documents:
            return 0
        driver = self._require_driver()
        rows = [d.model_dump(mode="json") for d in documents]

        async def _tx(tx, batch):
            await tx.run(
                """
                UNWIND $batch AS row
                MERGE (d:ScientificDocument {document_id: row.document_id})
                SET d.research_id = row.research_id, d.source_paper_id = row.source_paper_id,
                    d.filename = row.filename, d.page_count = row.page_count,
                    d.extraction_status = row.extraction_status
                """,
                batch=batch,
            )

        async with driver.session(database=self.database) as session:
            await session.execute_write(_tx, rows)
        return len(rows)

    async def upsert_claims(self, claims: list[GraphClaimNode]) -> int:
        if not claims:
            return 0
        driver = self._require_driver()
        rows = [c.model_dump(mode="json") for c in claims]

        async def _tx(tx, batch):
            await tx.run(
                """
                UNWIND $batch AS row
                MERGE (c:ScientificClaim {claim_id: row.claim_id})
                SET c.claim_text = row.claim_text, c.claim_type = row.claim_type,
                    c.document_id = row.document_id, c.research_id = row.research_id,
                    c.page_number = row.page_number, c.validation_status = row.validation_status
                """,
                batch=batch,
            )

        async with driver.session(database=self.database) as session:
            await session.execute_write(_tx, rows)
        return len(rows)

    async def upsert_evidence(self, passages: list[EvidencePassageNode]) -> int:
        if not passages:
            return 0
        driver = self._require_driver()
        rows = [p.model_dump(mode="json") for p in passages]

        async def _tx(tx, batch):
            await tx.run(
                """
                UNWIND $batch AS row
                MERGE (ev:EvidencePassage {evidence_id: row.evidence_id})
                SET ev.document_id = row.document_id, ev.research_id = row.research_id,
                    ev.page_number = row.page_number, ev.passage_text = row.passage_text
                """,
                batch=batch,
            )

        async with driver.session(database=self.database) as session:
            await session.execute_write(_tx, rows)
        return len(rows)

    async def upsert_relationship_assertions(
        self, assertions: list[RelationshipAssertion]
    ) -> int:
        if not assertions:
            return 0
        driver = self._require_driver()
        rows = [
            {
                "assertion_id": a.assertion_id,
                "subject_entity_id": a.subject_entity_id,
                "predicate": a.predicate.value,
                "object_entity_id": a.object_entity_id,
                "research_id": a.research_id,
                "source_document_id": a.source_document_id,
                "evidence_ids": a.evidence_ids,
                "source_page_numbers": a.source_page_numbers,
                "supporting_passages": a.supporting_passages,
                "extraction_method": a.extraction_method,
                "confidence": a.confidence,
                "verification_status": a.verification_status.value,
            }
            for a in assertions
        ]

        async def _tx(tx, batch):
            await tx.run(
                """
                UNWIND $batch AS row
                MERGE (a:RelationshipAssertion {assertion_id: row.assertion_id})
                SET a.predicate = row.predicate, a.research_id = row.research_id,
                    a.source_document_id = row.source_document_id,
                    a.confidence = row.confidence, a.verification_status = row.verification_status,
                    a.extraction_method = row.extraction_method
                WITH a, row
                MATCH (s:ScientificEntity {entity_id: row.subject_entity_id})
                MATCH (o:ScientificEntity {entity_id: row.object_entity_id})
                MERGE (a)-[:HAS_SUBJECT]->(s)
                MERGE (a)-[:HAS_OBJECT]->(o)
                WITH a, row
                UNWIND row.evidence_ids AS eid
                MATCH (ev:EvidencePassage {evidence_id: eid})
                MERGE (a)-[:SUPPORTED_BY]->(ev)
                """,
                batch=batch,
            )

        async with driver.session(database=self.database) as session:
            await session.execute_write(_tx, rows)
        return len(rows)

    async def find_entity(self, entity_id: str) -> GraphEntityNode | None:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                "MATCH (e:ScientificEntity {entity_id: $eid}) RETURN e LIMIT 1",
                eid=entity_id,
            )
            rec = await res.single()
            if not rec:
                return None
            node = dict(rec["e"])
            return GraphEntityNode(
                entity_id=node["entity_id"],
                original_name=node["original_name"],
                canonical_name=node["canonical_name"],
                normalized_search_name=node["normalized_search_name"],
                entity_type=EntityCategory(node["entity_type"]),
                aliases=list(node.get("aliases", [])),
                source_document_ids=list(node.get("source_document_ids", [])),
                source_paper_ids=list(node.get("source_paper_ids", [])),
                research_ids=list(node.get("research_ids", [])),
            )

    async def search_entities(
        self,
        *,
        query: str = "",
        entity_type: str | None = None,
        research_id: str | None = None,
        limit: int = 50,
    ) -> list[GraphEntityNode]:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                MATCH (e:ScientificEntity)
                WHERE ($q = '' OR toLower(e.canonical_name) CONTAINS toLower($q))
                  AND ($etype IS NULL OR e.entity_type = $etype)
                  AND ($rid IS NULL OR $rid IN e.research_ids)
                RETURN e LIMIT $limit
                """,
                q=query.strip(),
                etype=entity_type,
                rid=research_id,
                limit=limit,
            )
            records = await res.data()
            return [
                GraphEntityNode(
                    entity_id=r["e"]["entity_id"],
                    original_name=r["e"]["original_name"],
                    canonical_name=r["e"]["canonical_name"],
                    normalized_search_name=r["e"]["normalized_search_name"],
                    entity_type=EntityCategory(r["e"]["entity_type"]),
                    aliases=list(r["e"].get("aliases", [])),
                    source_document_ids=list(r["e"].get("source_document_ids", [])),
                    research_ids=list(r["e"].get("research_ids", [])),
                )
                for r in records
            ]

    async def get_entity_details(self, entity_id: str) -> dict[str, Any] | None:
        ent = await self.find_entity(entity_id)
        if not ent:
            return None
        rels = await self.get_entity_relationships(entity_id)
        ev = await self.get_entity_evidence(entity_id)
        return {
            "entity": ent.model_dump(mode="json"),
            "relationships": [r.model_dump(mode="json") for r in rels],
            "evidence": [e.model_dump(mode="json") for e in ev],
        }

    async def get_entity_relationships(
        self, entity_id: str, *, max_hops: int = 1, limit: int = 100
    ) -> list[RelationshipAssertion]:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                MATCH (s:ScientificEntity)<-[:HAS_SUBJECT]-(a:RelationshipAssertion)-[:HAS_OBJECT]->(o:ScientificEntity)
                WHERE s.entity_id = $eid OR o.entity_id = $eid
                RETURN a, s.entity_id AS sid, o.entity_id AS oid LIMIT $limit
                """,
                eid=entity_id,
                limit=limit,
            )
            rows = await res.data()
            return [
                RelationshipAssertion(
                    assertion_id=r["a"]["assertion_id"],
                    subject_entity_id=r["sid"],
                    predicate=ScientificPredicate(r["a"]["predicate"]),
                    object_entity_id=r["oid"],
                    research_id=r["a"].get("research_id"),
                    source_document_id=r["a"]["source_document_id"],
                    confidence=float(r["a"].get("confidence", 0.5)),
                    verification_status=VerificationStatus(r["a"]["verification_status"]),
                )
                for r in rows
            ]

    async def get_entity_evidence(self, entity_id: str) -> list[EvidencePassageNode]:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                MATCH (e:ScientificEntity {entity_id: $eid})<-[:HAS_SUBJECT|HAS_OBJECT]-(a:RelationshipAssertion)-[:SUPPORTED_BY]->(ev:EvidencePassage)
                RETURN DISTINCT ev LIMIT 100
                """,
                eid=entity_id,
            )
            rows = await res.data()
            return [EvidencePassageNode(**r["ev"]) for r in rows]

    async def get_subgraph(
        self,
        *,
        research_id: str | None = None,
        max_hops: int = 2,
        max_nodes: int = 200,
    ) -> tuple[list[GraphEntityNode], list[RelationshipAssertion]]:
        nodes = await self.search_entities(research_id=research_id, limit=max_nodes)
        edges: list[RelationshipAssertion] = []
        seen: set[str] = set()
        for n in nodes[:50]:
            for rel in await self.get_entity_relationships(n.entity_id, limit=50):
                if rel.assertion_id not in seen:
                    seen.add(rel.assertion_id)
                    edges.append(rel)
        return nodes, edges

    async def get_statistics(self, research_id: str | None = None) -> GraphStatistics:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                RETURN
                  count { (e:ScientificEntity) } AS entities,
                  count { (p:ResearchPaper) } AS papers,
                  count { (d:ScientificDocument) } AS docs,
                  count { (c:ScientificClaim) } AS claims,
                  count { (ev:EvidencePassage) } AS evidence,
                  count { (a:RelationshipAssertion) } AS assertions
                """
            )
            rec = await res.single()
            if not rec:
                return GraphStatistics(backend=self.backend_name, persistent=True)
            return GraphStatistics(
                backend=self.backend_name,
                persistent=True,
                node_count=(
                    rec["entities"] + rec["papers"] + rec["docs"] + rec["claims"] + rec["evidence"] + rec["assertions"]
                ),
                entity_count=rec["entities"],
                research_paper_count=rec["papers"],
                document_count=rec["docs"],
                claim_count=rec["claims"],
                evidence_count=rec["evidence"],
                relationship_assertion_count=rec["assertions"],
            )

    async def list_claims(self, research_id: str | None = None) -> list[GraphClaimNode]:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                MATCH (c:ScientificClaim)
                WHERE $rid IS NULL OR c.research_id = $rid
                RETURN c LIMIT 200
                """,
                rid=research_id,
            )
            return [GraphClaimNode(**r["c"]) for r in await res.data()]

    async def list_review_assertions(
        self, status: VerificationStatus | None = None
    ) -> list[RelationshipAssertion]:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                MATCH (s:ScientificEntity)<-[:HAS_SUBJECT]-(a:RelationshipAssertion)-[:HAS_OBJECT]->(o:ScientificEntity)
                WHERE $status IS NULL OR a.verification_status = $status
                RETURN a, s.entity_id AS sid, o.entity_id AS oid LIMIT 100
                """,
                status=status.value if status else None,
            )
            return [
                RelationshipAssertion(
                    assertion_id=r["a"]["assertion_id"],
                    subject_entity_id=r["sid"],
                    predicate=ScientificPredicate(r["a"]["predicate"]),
                    object_entity_id=r["oid"],
                    source_document_id=r["a"]["source_document_id"],
                    verification_status=VerificationStatus(r["a"]["verification_status"]),
                )
                for r in await res.data()
            ]

    async def update_assertion_status(
        self,
        assertion_id: str,
        status: VerificationStatus,
        notes: str | None = None,
    ) -> RelationshipAssertion | None:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            res = await session.run(
                """
                MATCH (s:ScientificEntity)<-[:HAS_SUBJECT]-(a:RelationshipAssertion {assertion_id: $aid})-[:HAS_OBJECT]->(o:ScientificEntity)
                SET a.verification_status = $status, a.reviewer_notes = $notes
                RETURN a, s.entity_id AS sid, o.entity_id AS oid
                """,
                aid=assertion_id,
                status=status.value,
                notes=notes,
            )
            rec = await res.single()
            if not rec:
                return None
            return RelationshipAssertion(
                assertion_id=rec["a"]["assertion_id"],
                subject_entity_id=rec["sid"],
                predicate=ScientificPredicate(rec["a"]["predicate"]),
                object_entity_id=rec["oid"],
                source_document_id=rec["a"]["source_document_id"],
                verification_status=status,
                reviewer_notes=notes,
            )

    async def merge_entities(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str,
        reason: str,
        merged_by: str,
    ) -> EntityMergeRecord:
        src = await self.find_entity(source_entity_id)
        tgt = await self.find_entity(target_entity_id)
        if not src or not tgt:
            raise NotFoundError("Source or target entity not found for merge.")
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            await session.run(
                """
                MATCH (src:ScientificEntity {entity_id: $src_id})
                MATCH (tgt:ScientificEntity {entity_id: $tgt_id})
                SET tgt.aliases = tgt.aliases + src.aliases + [src.canonical_name]
                WITH src, tgt
                OPTIONAL MATCH (a:RelationshipAssertion)-[r:HAS_SUBJECT]->(src)
                FOREACH (_ IN CASE WHEN r IS NOT NULL THEN [1] ELSE [] END | DELETE r MERGE (a)-[:HAS_SUBJECT]->(tgt))
                WITH src, tgt
                OPTIONAL MATCH (a2:RelationshipAssertion)-[r2:HAS_OBJECT]->(src)
                FOREACH (_ IN CASE WHEN r2 IS NOT NULL THEN [1] ELSE [] END | DELETE r2 MERGE (a2)-[:HAS_OBJECT]->(tgt))
                DETACH DELETE src
                """,
                src_id=source_entity_id,
                tgt_id=target_entity_id,
            )
        return EntityMergeRecord(
            merge_id=str(uuid.uuid4()),
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            reason=reason,
            merged_by=merged_by,
            merged_at=datetime.now(UTC),
        )

    async def health_check(self) -> dict[str, Any]:
        ok = await self.verify_connectivity()
        return {
            "backend": self.backend_name,
            "persistent": self.persistent,
            "connected": ok,
            "message": "Neo4j Community Edition connected." if ok else "Neo4j unreachable.",
        }
