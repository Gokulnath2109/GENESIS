from abc import ABC, abstractmethod
from typing import Any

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


class GraphStore(ABC):
    """Abstract storage interface for the GENESIS Scientific Knowledge Graph."""

    backend_name: str
    persistent: bool

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def verify_connectivity(self) -> bool: ...

    @abstractmethod
    async def close(self) -> None: ...

    @abstractmethod
    async def create_constraints(self) -> None: ...

    @abstractmethod
    async def upsert_entities(self, entities: list[GraphEntityNode]) -> int: ...

    @abstractmethod
    async def upsert_papers(self, papers: list[GraphPaperNode]) -> int: ...

    @abstractmethod
    async def upsert_documents(self, documents: list[GraphDocumentNode]) -> int: ...

    @abstractmethod
    async def upsert_claims(self, claims: list[GraphClaimNode]) -> int: ...

    @abstractmethod
    async def upsert_evidence(self, passages: list[EvidencePassageNode]) -> int: ...

    @abstractmethod
    async def upsert_relationship_assertions(
        self, assertions: list[RelationshipAssertion]
    ) -> int: ...

    @abstractmethod
    async def find_entity(self, entity_id: str) -> GraphEntityNode | None: ...

    @abstractmethod
    async def search_entities(
        self,
        *,
        query: str = "",
        entity_type: str | None = None,
        research_id: str | None = None,
        limit: int = 50,
    ) -> list[GraphEntityNode]: ...

    @abstractmethod
    async def get_entity_details(self, entity_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    async def get_entity_relationships(
        self, entity_id: str, *, max_hops: int = 1, limit: int = 100
    ) -> list[RelationshipAssertion]: ...

    @abstractmethod
    async def get_entity_evidence(self, entity_id: str) -> list[EvidencePassageNode]: ...

    @abstractmethod
    async def get_subgraph(
        self,
        *,
        research_id: str | None = None,
        max_hops: int = 2,
        max_nodes: int = 200,
    ) -> tuple[list[GraphEntityNode], list[RelationshipAssertion]]: ...

    @abstractmethod
    async def get_statistics(self, research_id: str | None = None) -> GraphStatistics: ...

    @abstractmethod
    async def list_claims(self, research_id: str | None = None) -> list[GraphClaimNode]: ...

    @abstractmethod
    async def list_review_assertions(
        self, status: VerificationStatus | None = None
    ) -> list[RelationshipAssertion]: ...

    @abstractmethod
    async def update_assertion_status(
        self,
        assertion_id: str,
        status: VerificationStatus,
        notes: str | None = None,
    ) -> RelationshipAssertion | None: ...

    @abstractmethod
    async def merge_entities(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str,
        reason: str,
        merged_by: str,
    ) -> EntityMergeRecord: ...

    @abstractmethod
    async def health_check(self) -> dict[str, Any]: ...
