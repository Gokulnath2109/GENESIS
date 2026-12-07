import uuid
from collections import deque
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import NotFoundError
from app.knowledge_graph.exceptions import GraphOntologyError
from app.knowledge_graph.ontology import VerificationStatus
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


class InMemoryGraphStore(GraphStore):
    """Non-persistent in-memory graph store for local development and automated tests."""

    backend_name = "memory"
    persistent = False

    def __init__(self) -> None:
        self.entities: dict[str, GraphEntityNode] = {}
        self.papers: dict[str, GraphPaperNode] = {}
        self.documents: dict[str, GraphDocumentNode] = {}
        self.claims: dict[str, GraphClaimNode] = {}
        self.evidence: dict[str, EvidencePassageNode] = {}
        self.assertions: dict[str, RelationshipAssertion] = {}
        self.merge_history: list[EntityMergeRecord] = []

    async def connect(self) -> None:
        return None

    async def verify_connectivity(self) -> bool:
        return True

    async def close(self) -> None:
        return None

    async def create_constraints(self) -> None:
        return None

    async def upsert_entities(self, entities: list[GraphEntityNode]) -> int:
        for ent in entities:
            existing = self.entities.get(ent.entity_id)
            if existing:
                merged_aliases = list(dict.fromkeys([*existing.aliases, *ent.aliases]))
                merged_docs = list(dict.fromkeys([*existing.source_document_ids, *ent.source_document_ids]))
                merged_papers = list(dict.fromkeys([*existing.source_paper_ids, *ent.source_paper_ids]))
                merged_res = list(dict.fromkeys([*existing.research_ids, *ent.research_ids]))
                merged_ext = {**existing.external_ids, **ent.external_ids}
                self.entities[ent.entity_id] = existing.model_copy(
                    update={
                        "aliases": merged_aliases,
                        "source_document_ids": merged_docs,
                        "source_paper_ids": merged_papers,
                        "research_ids": merged_res,
                        "external_ids": merged_ext,
                        "updated_at": datetime.now(UTC),
                    }
                )
            else:
                self.entities[ent.entity_id] = ent
        return len(entities)

    async def upsert_papers(self, papers: list[GraphPaperNode]) -> int:
        for p in papers:
            self.papers[p.paper_id] = p
        return len(papers)

    async def upsert_documents(self, documents: list[GraphDocumentNode]) -> int:
        for d in documents:
            self.documents[d.document_id] = d
        return len(documents)

    async def upsert_claims(self, claims: list[GraphClaimNode]) -> int:
        for c in claims:
            self.claims[c.claim_id] = c
        return len(claims)

    async def upsert_evidence(self, passages: list[EvidencePassageNode]) -> int:
        for ev in passages:
            self.evidence[ev.evidence_id] = ev
        return len(passages)

    async def upsert_relationship_assertions(
        self, assertions: list[RelationshipAssertion]
    ) -> int:
        for a in assertions:
            existing = self.assertions.get(a.assertion_id)
            if existing:
                self.assertions[a.assertion_id] = existing.model_copy(
                    update={
                        "evidence_ids": list(dict.fromkeys([*existing.evidence_ids, *a.evidence_ids])),
                        "source_page_numbers": sorted(
                            set([*existing.source_page_numbers, *a.source_page_numbers])
                        ),
                        "supporting_passages": list(
                            dict.fromkeys([*existing.supporting_passages, *a.supporting_passages])
                        ),
                        "updated_at": datetime.now(UTC),
                    }
                )
            else:
                self.assertions[a.assertion_id] = a
        return len(assertions)

    async def find_entity(self, entity_id: str) -> GraphEntityNode | None:
        return self.entities.get(entity_id)

    async def search_entities(
        self,
        *,
        query: str = "",
        entity_type: str | None = None,
        research_id: str | None = None,
        limit: int = 50,
    ) -> list[GraphEntityNode]:
        q = query.strip().lower()
        results: list[GraphEntityNode] = []
        for ent in self.entities.values():
            if entity_type and ent.entity_type.value.lower() != entity_type.lower():
                continue
            if research_id and research_id not in ent.research_ids:
                continue
            if q:
                haystack = " ".join(
                    [ent.canonical_name, ent.original_name, ent.normalized_search_name, *ent.aliases]
                ).lower()
                if q not in haystack:
                    continue
            results.append(ent)
            if len(results) >= limit:
                break
        return results

    async def get_entity_details(self, entity_id: str) -> dict[str, Any] | None:
        ent = self.entities.get(entity_id)
        if not ent:
            return None
        rels = await self.get_entity_relationships(entity_id, max_hops=1, limit=100)
        ev = await self.get_entity_evidence(entity_id)
        return {
            "entity": ent.model_dump(mode="json"),
            "relationships": [r.model_dump(mode="json") for r in rels],
            "evidence": [e.model_dump(mode="json") for e in ev],
        }

    async def get_entity_relationships(
        self, entity_id: str, *, max_hops: int = 1, limit: int = 100
    ) -> list[RelationshipAssertion]:
        if entity_id not in self.entities:
            return []
        visited_entities = {entity_id}
        queue: deque[tuple[str, int]] = deque([(entity_id, 0)])
        collected: dict[str, RelationshipAssertion] = {}

        while queue and len(collected) < limit:
            curr_id, depth = queue.popleft()
            if depth >= max_hops:
                continue
            for a in self.assertions.values():
                if a.subject_entity_id == curr_id or a.object_entity_id == curr_id:
                    collected[a.assertion_id] = a
                    neighbor = (
                        a.object_entity_id if a.subject_entity_id == curr_id else a.subject_entity_id
                    )
                    if neighbor not in visited_entities:
                        visited_entities.add(neighbor)
                        queue.append((neighbor, depth + 1))
                if len(collected) >= limit:
                    break
        return list(collected.values())

    async def get_entity_evidence(self, entity_id: str) -> list[EvidencePassageNode]:
        rels = await self.get_entity_relationships(entity_id, max_hops=1, limit=100)
        ev_ids = {eid for r in rels for eid in r.evidence_ids}
        return [self.evidence[eid] for eid in ev_ids if eid in self.evidence]

    async def get_subgraph(
        self,
        *,
        research_id: str | None = None,
        max_hops: int = 2,
        max_nodes: int = 200,
    ) -> tuple[list[GraphEntityNode], list[RelationshipAssertion]]:
        nodes = [
            e
            for e in self.entities.values()
            if not research_id or research_id in e.research_ids
        ][:max_nodes]
        node_ids = {n.entity_id for n in nodes}
        edges = [
            a
            for a in self.assertions.values()
            if a.subject_entity_id in node_ids
            and a.object_entity_id in node_ids
            and (not research_id or a.research_id == research_id)
        ]
        return nodes, edges

    async def get_statistics(self, research_id: str | None = None) -> GraphStatistics:
        entities = [
            e for e in self.entities.values() if not research_id or research_id in e.research_ids
        ]
        assertions = [
            a for a in self.assertions.values() if not research_id or a.research_id == research_id
        ]
        docs = [
            d for d in self.documents.values() if not research_id or d.research_id == research_id
        ]
        claims = [
            c for c in self.claims.values() if not research_id or c.research_id == research_id
        ]
        ev = [
            p for p in self.evidence.values() if not research_id or p.research_id == research_id
        ]
        return GraphStatistics(
            backend=self.backend_name,
            persistent=self.persistent,
            node_count=len(entities) + len(self.papers) + len(docs) + len(claims) + len(ev) + len(assertions),
            relationship_assertion_count=len(assertions),
            entity_count=len(entities),
            research_paper_count=len(self.papers),
            document_count=len(docs),
            claim_count=len(claims),
            evidence_count=len(ev),
            candidate_relationship_count=sum(
                1 for a in assertions if a.verification_status == VerificationStatus.CANDIDATE
            ),
            human_verified_relationship_count=sum(
                1 for a in assertions if a.verification_status == VerificationStatus.HUMAN_VERIFIED
            ),
        )

    async def list_claims(self, research_id: str | None = None) -> list[GraphClaimNode]:
        return [
            c for c in self.claims.values() if not research_id or c.research_id == research_id
        ]

    async def list_review_assertions(
        self, status: VerificationStatus | None = None
    ) -> list[RelationshipAssertion]:
        if status is None:
            return [
                a
                for a in self.assertions.values()
                if a.verification_status
                in (
                    VerificationStatus.CANDIDATE,
                    VerificationStatus.REQUIRES_REVIEW,
                    VerificationStatus.CONTRADICTED,
                )
            ]
        return [a for a in self.assertions.values() if a.verification_status == status]

    async def update_assertion_status(
        self,
        assertion_id: str,
        status: VerificationStatus,
        notes: str | None = None,
    ) -> RelationshipAssertion | None:
        existing = self.assertions.get(assertion_id)
        if not existing:
            return None
        updated = existing.model_copy(
            update={
                "verification_status": status,
                "reviewer_notes": notes if notes is not None else existing.reviewer_notes,
                "updated_at": datetime.now(UTC),
            }
        )
        self.assertions[assertion_id] = updated
        return updated

    async def merge_entities(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str,
        reason: str,
        merged_by: str,
    ) -> EntityMergeRecord:
        src = self.entities.get(source_entity_id)
        tgt = self.entities.get(target_entity_id)
        if not src or not tgt:
            raise NotFoundError("Source or target entity not found for merge.")
        if src.entity_type != tgt.entity_type:
            raise GraphOntologyError(
                f"Cannot merge entities of different types ({src.entity_type.value} vs {tgt.entity_type.value})."
            )

        updated_tgt = tgt.model_copy(
            update={
                "aliases": list(dict.fromkeys([*tgt.aliases, src.canonical_name, src.original_name, *src.aliases])),
                "source_document_ids": list(dict.fromkeys([*tgt.source_document_ids, *src.source_document_ids])),
                "source_paper_ids": list(dict.fromkeys([*tgt.source_paper_ids, *src.source_paper_ids])),
                "research_ids": list(dict.fromkeys([*tgt.research_ids, *src.research_ids])),
                "external_ids": {**src.external_ids, **tgt.external_ids},
                "updated_at": datetime.now(UTC),
            }
        )
        self.entities[target_entity_id] = updated_tgt

        # Redirect assertions cleanly without discarding evidence
        for aid, assertion in list(self.assertions.items()):
            subj = target_entity_id if assertion.subject_entity_id == source_entity_id else assertion.subject_entity_id
            obj = target_entity_id if assertion.object_entity_id == source_entity_id else assertion.object_entity_id
            if subj != assertion.subject_entity_id or obj != assertion.object_entity_id:
                self.assertions[aid] = assertion.model_copy(
                    update={"subject_entity_id": subj, "object_entity_id": obj, "updated_at": datetime.now(UTC)}
                )

        del self.entities[source_entity_id]
        record = EntityMergeRecord(
            merge_id=str(uuid.uuid4()),
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            reason=reason,
            merged_by=merged_by,
            merged_at=datetime.now(UTC),
        )
        self.merge_history.append(record)
        return record

    async def health_check(self) -> dict[str, Any]:
        return {
            "backend": self.backend_name,
            "persistent": self.persistent,
            "connected": True,
            "message": "Non-persistent InMemoryGraphStore active.",
        }
