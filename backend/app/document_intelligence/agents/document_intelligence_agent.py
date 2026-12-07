from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.schemas import (
    AgentCapability,
    AgentHealthStatus,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)
from app.core.exceptions import ValidationDomainError
from app.db.session import AsyncSessionLocal
from app.document_intelligence.schemas import DocumentExtractionResult
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
    get_document_intelligence_service,
)


class DocumentIntelligenceAgent(BaseAgent):
    """Production Document Intelligence Agent implementing Module 02 BaseAgent."""

    def __init__(self, service: DocumentIntelligenceService | None = None) -> None:
        self.agent_id = "agt-doc-real-02"
        self.name = "Scientific Document Intelligence Agent"
        self.description = (
            "Extracts structured sections, tables, figures, equations, references, "
            "entities, and evidence-linked claims from uploaded scientific PDFs."
        )
        self.agent_type = "document_intelligence"
        self.capabilities = [AgentCapability.DOCUMENT_INTELLIGENCE]
        self.version = "0.4.0"
        self.is_demo = False
        self.allowed_tools = ["pdfplumber_extractor", "pypdf_metadata", "evidence_validator"]
        self.execution_limits = ExecutionLimits(timeout_seconds=120.0, max_retries=1)
        self.output_schema = DocumentExtractionResult.model_json_schema()
        self._service = service or get_document_intelligence_service()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        doc_id = task_input.parameters.get("document_id")
        if not doc_id:
            return AgentTaskOutput(
                task_id=task_input.task_id,
                agent_id=self.agent_id,
                status="completed",
                is_demo_output=False,
                summary="No document_id provided in task parameters; skipped document extraction.",
                structured_data={"extraction_status": "missing_input"},
            )

        async with AsyncSessionLocal() as db:
            result = await self._service.process_document(db, str(doc_id))

        if not isinstance(result, DocumentExtractionResult):
            raise ValidationDomainError("Extraction output failed schema validation.")

        summary = (
            f"Processed document '{result.document_id}' ({result.metadata.page_count} pages): "
            f"{len(result.sections)} sections, {len(result.tables)} tables, "
            f"{len(result.entities)} entities, {len(result.claims)} evidence-linked claims. "
            f"Status: {result.extraction_status}."
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=result.model_dump(mode="json"),
            requires_human_review=False,
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Native PDF extraction pipeline ready.",
        )


def register_document_intelligence_agent(
    registry: AgentRegistry, service: DocumentIntelligenceService | None = None
) -> DocumentIntelligenceAgent:
    agent = DocumentIntelligenceAgent(service=service)
    registry.register_agent(agent, is_available=True)
    return agent
