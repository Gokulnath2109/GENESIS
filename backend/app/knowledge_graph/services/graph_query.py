from app.knowledge_graph.config import get_kg_config
from app.knowledge_graph.ontology import map_category_to_reactflow_type
from app.knowledge_graph.schemas import (
    ReactFlowKnowledgeEdge,
    ReactFlowKnowledgeGraphResponse,
    ReactFlowKnowledgeNode,
)
from app.knowledge_graph.storage.base import GraphStore


class KnowledgeGraphQueryService:
    """Bounded graph exploration, search, and React Flow projection service."""

    def __init__(self, store: GraphStore) -> None:
        self.store = store

    async def get_reactflow_graph(
        self,
        *,
        research_id: str | None = None,
        max_hops: int | None = None,
        max_nodes: int | None = None,
    ) -> ReactFlowKnowledgeGraphResponse:
        cfg = get_kg_config()
        bounded_hops = min(max_hops or cfg.max_hops, cfg.max_hops)
        bounded_nodes = min(max_nodes or cfg.max_nodes, cfg.max_nodes)

        entities, assertions = await self.store.get_subgraph(
            research_id=research_id,
            max_hops=bounded_hops,
            max_nodes=bounded_nodes,
        )

        rf_nodes: list[ReactFlowKnowledgeNode] = []
        for idx, ent in enumerate(entities):
            rf_nodes.append(
                ReactFlowKnowledgeNode(
                    id=ent.entity_id,
                    label=ent.canonical_name,
                    entity_type=map_category_to_reactflow_type(ent.entity_type.value),
                    summary=f"{ent.entity_type.value} ({ent.extraction_method})",
                    paper_references=ent.source_paper_ids,
                    source_documents=ent.source_document_ids,
                    position={"x": 80 + (idx % 4) * 280, "y": 80 + (idx // 4) * 160},
                )
            )

        rf_edges = [
            ReactFlowKnowledgeEdge(
                id=a.assertion_id,
                source=a.subject_entity_id,
                target=a.object_entity_id,
                relationship=a.predicate.value.lower(),
                confidence=a.confidence,
                verification_status=a.verification_status.value,
                evidence_references=a.evidence_ids,
            )
            for a in assertions
        ]

        return ReactFlowKnowledgeGraphResponse(
            project_id=research_id,
            module_available=True,
            backend=self.store.backend_name,
            persistent=self.store.persistent,
            nodes=rf_nodes,
            edges=rf_edges,
        )
