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
from app.scientific_reporting.repositories.report_repository import ReportRepository
from app.scientific_reporting.schemas import (
    GenerateReportRequest,
    ReportValidationStatus,
    ScientificReportRecord,
)
from app.scientific_reporting.services.report_service import ReportService


class ScientificReportingAgent(BaseAgent):
    """Production Scientific Reporting Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        service: ReportService | None = None,
        repo: ReportRepository | None = None,
    ) -> None:
        self.agent_id = "agt-rep-real-11"
        self.name = "Scientific Reporting & Document Synthesis Agent"
        self.description = (
            "Synthesizes structured scientific reports, citations, tables, figures, and "
            "multi-format exports (Markdown, HTML, PDF, DOCX, JSON) from Modules 01-12."
        )
        self.agent_type = "reporting"
        self.capabilities = [AgentCapability.REPORT_SYNTHESIS]
        self.version = "0.13.0"
        self.is_demo = False
        self.allowed_tools = [
            "report_context_collector",
            "citation_formatter",
            "table_generator",
            "figure_generator",
            "report_validator",
            "document_renderer",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.input_schema = GenerateReportRequest.model_json_schema()
        self.output_schema = ScientificReportRecord.model_json_schema()
        self._service = service or ReportService()
        self._repo = repo or ReportRepository()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = dict(task_input.parameters)
        if "research_id" not in params or params["research_id"] is None:
            params["research_id"] = task_input.research_id
        if "research_question" not in params or not params["research_question"]:
            params["research_question"] = task_input.research_question
        if "domain" not in params or not params["domain"]:
            params["domain"] = task_input.domain

        req = GenerateReportRequest.model_validate(params)
        persist = bool(params.get("persist", True))

        async with AsyncSessionLocal() as db:
            report = await self._service.generate_report(db, req)
            if persist:
                report = await self._repo.save_report(db, report)

        val_status = (
            report.validation_result.status.value
            if report.validation_result
            else ReportValidationStatus.INCOMPLETE.value
        )
        summary = (
            f"Generated {report.category.value} report '{report.report_id}' with "
            f"{len(report.sections)} section(s); validation={val_status}."
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed",
            is_demo_output=False,
            summary=summary,
            structured_data=report.model_dump(mode="json"),
            requires_human_review=(val_status != ReportValidationStatus.READY.value),
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Scientific Reporting renderers and collectors ready.",
        )


def register_scientific_reporting_agent(
    registry: AgentRegistry,
    service: ReportService | None = None,
    repo: ReportRepository | None = None,
) -> ScientificReportingAgent:
    agent = ScientificReportingAgent(service=service, repo=repo)
    registry.register_agent(agent, is_available=True)
    return agent
