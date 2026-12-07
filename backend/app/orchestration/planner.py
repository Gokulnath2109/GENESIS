from abc import ABC, abstractmethod
from typing import Any

from app.agents.schemas import AgentCapability
from app.orchestration.state import PlannedTask, RetryPolicy


class BaseResearchPlanner(ABC):
    """Pluggable interface for decomposing a research request into a task DAG."""

    planner_type: str

    @abstractmethod
    async def create_plan(
        self,
        *,
        research_id: str,
        research_question: str,
        domain: str,
        objectives: list[str],
        workflow_id: str | None = None,
        parameters: dict[str, Any] | None = None,
    ) -> list[PlannedTask]:
        """Return an ordered/DAG-linked list of planned tasks."""


class DeterministicBaselinePlanner(BaseResearchPlanner):
    """
    Baseline deterministic planner for Module 02.
    Explicitly non-LLM: decomposes domain-independent research requests into a
    reproducible DAG with parallel literature/document tasks and sequential
    synthesis/validation stages.
    """

    planner_type = "deterministic_baseline"

    async def create_plan(
        self,
        *,
        research_id: str,
        research_question: str,
        domain: str,
        objectives: list[str],
        workflow_id: str | None = None,
        parameters: dict[str, Any] | None = None,
    ) -> list[PlannedTask]:
        params = parameters or {}
        prefix = f"{workflow_id[:8]}-" if workflow_id else ""
        base_input = {
            "research_id": research_id,
            "research_question": research_question,
            "domain": domain,
            "objectives": objectives,
            **params,
        }

        return [
            PlannedTask(
                task_id=f"{prefix}task-lit-01",
                name="Retrieve Related Scientific Literature",
                description=f"Query scientific corpora for: {research_question}",
                required_capability=AgentCapability.LITERATURE_RETRIEVAL,
                dependencies=[],
                priority=1,
                input_data=base_input,
                retry_policy=RetryPolicy(max_retries=2),
            ),
            PlannedTask(
                task_id=f"{prefix}task-doc-02",
                name="Analyze Uploaded Research Documents",
                description="Parse uploaded PDFs and structured datasets in project corpus.",
                required_capability=AgentCapability.DOCUMENT_INTELLIGENCE,
                dependencies=[],
                priority=1,
                input_data=base_input,
                retry_policy=RetryPolicy(max_retries=2),
            ),
            PlannedTask(
                task_id=f"{prefix}task-kg-03",
                name="Construct Scientific Concept Relationships",
                description="Link entities, variables, and findings into a structured graph.",
                required_capability=AgentCapability.KNOWLEDGE_GRAPH_CONSTRUCTION,
                dependencies=[f"{prefix}task-lit-01", f"{prefix}task-doc-02"],
                priority=2,
                input_data=base_input,
            ),
            PlannedTask(
                task_id=f"{prefix}task-gap-04",
                name="Identify Candidate Research Gaps",
                description="Analyze concept coverage to locate under-explored research gaps.",
                required_capability=AgentCapability.RESEARCH_GAP_IDENTIFICATION,
                dependencies=[f"{prefix}task-kg-03"],
                priority=3,
                input_data=base_input,
            ),
            PlannedTask(
                task_id=f"{prefix}task-hyp-05",
                name="Generate Candidate Hypotheses",
                description="Synthesize testable scientific hypotheses grounded in identified gaps.",
                required_capability=AgentCapability.HYPOTHESIS_GENERATION,
                dependencies=[f"{prefix}task-gap-04"],
                priority=4,
                input_data=base_input,
            ),
            PlannedTask(
                task_id=f"{prefix}task-critic-06",
                name="Evaluate & Critique Hypotheses",
                description="Audit hypotheses for methodological rigor and human review checkpoints.",
                required_capability=AgentCapability.SCIENTIFIC_CRITIQUE,
                dependencies=[f"{prefix}task-hyp-05"],
                priority=5,
                input_data=base_input,
            ),
            PlannedTask(
                task_id=f"{prefix}task-rep-07",
                name="Compile Structured Research Report",
                description="Assemble validated findings and references into final report payload.",
                required_capability=AgentCapability.REPORT_SYNTHESIS,
                dependencies=[f"{prefix}task-critic-06"],
                priority=6,
                input_data=base_input,
            ),
        ]
