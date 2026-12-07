from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.schemas import (
    AgentCapability,
    AgentHealthStatus,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)
from app.db.session import AsyncSessionLocal
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
    get_document_intelligence_service,
)
from app.knowledge_graph.ingestion.module04_adapter import build_bundle_from_module04
from app.knowledge_graph.schemas import GraphIngestionResult
from app.knowledge_graph.services.graph_construction import GraphConstructionService
from app.knowledge_graph.storage import get_graph_store
from app.knowledge_graph.storage.base import GraphStore


class KnowledgeGraphAgent(BaseAgent):
    """Production Knowledge Graph Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        *,
        store: GraphStore | None = None,
        doc_service: DocumentIntelligenceService | None = None,
    ) -> None:
        self.agent_id = "agt-kg-real-03"
        self.name = "Scientific Knowledge Graph Agent"
        self.description = (
            "Normalizes entities, resolves identities, extracts evidence-backed "
            "relationship assertions, and constructs the scientific knowledge graph."
        )
        self.agent_type = "knowledge_graph"
        self.capabilities = [AgentCapability.KNOWLEDGE_GRAPH_CONSTRUCTION]
        self.version = "0.5.0"
        self.is_demo = False
        self.allowed_tools = ["graph_store", "entity_resolver", "relationship_extractor"]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.output_schema = GraphIngestionResult.model_json_schema()
        self._store = store or get_graph_store()
        self._doc_service = doc_service or get_document_intelligence_service()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        doc_id = task_input.parameters.get("document_id")
        if not doc_id:
            stats = await self._store.get_statistics(research_id=task_input.research_id)
            return AgentTaskOutput(
                task_id=task_input.task_id,
                agent_id=self.agent_id,
                status="completed",
                is_demo_output=False,
                summary=(
                    f"No document_id provided; graph currently holds {stats.entity_count} "
                    f"entities and {stats.relationship_assertion_count} assertions."
                ),
                structured_data=stats.model_dump(mode="json"),
            )

        async with AsyncSessionLocal() as db:
            extraction = await self._doc_service.get_extraction_result(db, str(doc_id))

        bundle = build_bundle_from_module04(
            extraction, research_id=task_input.research_id
        )
        builder = GraphConstructionService(self._store)
        result = await builder.ingest_bundle(bundle)

        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=(
                f"Ingested document '{result.document_id}': "
                f"{result.entities_upserted} entities, {result.claims_upserted} claims, "
                f"{result.assertions_upserted} relationship assertions."
            ),
            structured_data=result.model_dump(mode="json"),
        )

    async def health_check(self) -> AgentHealthStatus:
        health = await self._store.health_check()
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=bool(health.get("connected")),
            is_demo=False,
            message=str(health.get("message", "Graph store check completed.")),
        )


def register_knowledge_graph_agent(
    registry: AgentRegistry,
    *,
    store: GraphStore | None = None,
    doc_service: DocumentIntelligenceService | None = None,
) -> KnowledgeGraphAgent:
    agent = KnowledgeGraphAgent(store=store, doc_service=doc_service)
    registry.register_agent(agent, is_available=True)
    return agent
