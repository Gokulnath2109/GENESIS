from dataclasses import dataclass

from app.agents.base import BaseAgent
from app.agents.demo_agent import DemoAgent
from app.agents.schemas import AgentCapability, AgentMetadata, ExecutionLimits
from app.core.config import get_settings
from app.core.exceptions import AgentUnavailableError


@dataclass
class AgentRegistration:
    metadata: AgentMetadata
    instance: BaseAgent | None = None


class AgentRegistry:
    """Central registry for discovering, inspecting, and selecting GENESIS agents."""

    def __init__(self) -> None:
        self._agents: dict[str, AgentRegistration] = {}

    def register_definition(
        self,
        metadata: AgentMetadata,
        instance: BaseAgent | None = None,
    ) -> None:
        self._agents[metadata.agent_id] = AgentRegistration(
            metadata=metadata,
            instance=instance,
        )

    def register_agent(self, agent: BaseAgent, is_available: bool = True) -> None:
        self._agents[agent.agent_id] = AgentRegistration(
            metadata=agent.metadata(is_available=is_available),
            instance=agent,
        )

    def deregister(self, agent_id: str) -> None:
        self._agents.pop(agent_id, None)

    def set_availability(self, agent_id: str, is_available: bool) -> None:
        if agent_id in self._agents:
            self._agents[agent_id].metadata.is_available = is_available

    def list_all(self) -> list[AgentMetadata]:
        return [reg.metadata for reg in self._agents.values()]

    def get(self, agent_id: str) -> AgentRegistration | None:
        return self._agents.get(agent_id)

    def find_by_capability(
        self,
        capability: AgentCapability,
        *,
        allow_demo: bool = True,
        limit: int = 1,
    ) -> list[AgentRegistration]:
        matches: list[AgentRegistration] = []
        for reg in self._agents.values():
            if not reg.metadata.is_available:
                continue
            if capability not in reg.metadata.capabilities:
                continue
            if reg.metadata.is_demo and not allow_demo:
                continue
            matches.append(reg)
        # Prefer non-demo production agents before demo agents
        matches.sort(key=lambda r: (r.metadata.is_demo, r.metadata.agent_id))
        return matches[:limit]

    def select_agent_for_capability(
        self, capability: AgentCapability, *, allow_demo: bool = True
    ) -> AgentRegistration:
        matches = self.find_by_capability(capability, allow_demo=allow_demo, limit=1)
        if not matches:
            raise AgentUnavailableError(
                f"No available agent registered for capability '{capability.value}'."
            )
        return matches[0]


INITIAL_AGENT_DEFINITIONS: list[tuple[str, str, str, str, list[AgentCapability], list[str], bool]] = [
    (
        "agt-research-00",
        "Research Coordinator Agent",
        "Coordinates high-level research scope and objective alignment.",
        "coordinator",
        [AgentCapability.RESEARCH_COORDINATION],
        ["project_context_reader"],
        False,
    ),
    (
        "agt-lit-01",
        "Literature Agent",
        "Retrieves and ranks peer-reviewed scientific publications.",
        "literature",
        [AgentCapability.LITERATURE_RETRIEVAL],
        ["arxiv_search", "crossref_lookup"],
        False,
    ),
    (
        "agt-doc-02",
        "Document Intelligence Agent",
        "Parses PDFs, experimental tables, and structured datasets.",
        "document_intelligence",
        [AgentCapability.DOCUMENT_INTELLIGENCE],
        ["pdf_parser", "csv_profiler"],
        False,
    ),
    (
        "agt-kg-03",
        "Knowledge Graph Agent",
        "Constructs typed scientific concept and entity relationships.",
        "knowledge_graph",
        [AgentCapability.KNOWLEDGE_GRAPH_CONSTRUCTION],
        ["kg_writer"],
        False,
    ),
    (
        "agt-gap-04",
        "Research Gap Agent",
        "Identifies under-explored parameter spaces and open questions.",
        "gap_analysis",
        [AgentCapability.RESEARCH_GAP_IDENTIFICATION],
        ["kg_query"],
        False,
    ),
    (
        "agt-hyp-05",
        "Hypothesis Agent",
        "Formulates testable scientific hypotheses with explicit variables.",
        "hypothesis",
        [AgentCapability.HYPOTHESIS_GENERATION],
        ["hypothesis_store"],
        False,
    ),
    (
        "agt-math-06",
        "Mathematical Agent",
        "Verifies dimensional analysis, equations, and statistical bounds.",
        "mathematics",
        [AgentCapability.MATHEMATICAL_REASONING],
        ["symbolic_verifier"],
        False,
    ),
    (
        "agt-exp-07",
        "Experiment Design Agent",
        "Designs reproducible computational or laboratory experiment protocols.",
        "experiment_design",
        [AgentCapability.EXPERIMENT_DESIGN],
        ["protocol_builder"],
        False,
    ),
    (
        "agt-sim-08",
        "Simulation Agent",
        "Executes sandboxed computational simulations on approved datasets.",
        "simulation",
        [AgentCapability.COMPUTATIONAL_SIMULATION],
        ["sandboxed_runner"],
        False,
    ),
    (
        "agt-critic-09",
        "Critic Agent",
        "Audits methodology, contradictions, and reproducibility risks.",
        "critic",
        [AgentCapability.SCIENTIFIC_CRITIQUE],
        ["audit_logger"],
        True,
    ),
    (
        "agt-val-10",
        "Validation Agent",
        "Validates supporting evidence and statistical significance.",
        "validation",
        [AgentCapability.EVIDENCE_VALIDATION],
        ["evidence_checker"],
        False,
    ),
    (
        "agt-rep-11",
        "Reporting Agent",
        "Compiles validated findings and citations into structured reports.",
        "reporting",
        [AgentCapability.REPORT_SYNTHESIS],
        ["report_formatter"],
        False,
    ),
]


def build_default_registry(mock_agent_mode: bool | None = None) -> AgentRegistry:
    settings = get_settings()
    use_demo = settings.mock_agent_mode if mock_agent_mode is None else mock_agent_mode
    registry = AgentRegistry()

    for (
        agent_id,
        name,
        description,
        agent_type,
        capabilities,
        allowed_tools,
        requires_review,
    ) in INITIAL_AGENT_DEFINITIONS:
        if use_demo:
            demo = DemoAgent(
                agent_id=agent_id,
                name=name,
                description=description,
                agent_type=agent_type,
                capabilities=capabilities,
                allowed_tools=allowed_tools,
                requires_review=requires_review,
            )
            registry.register_agent(demo, is_available=True)
        else:
            metadata = AgentMetadata(
                agent_id=agent_id,
                name=name,
                description=description,
                agent_type=agent_type,
                capabilities=capabilities,
                version="0.1.0-contract",
                is_available=False,
                is_demo=False,
                allowed_tools=allowed_tools,
                execution_limits=ExecutionLimits(),
            )
            registry.register_definition(metadata, instance=None)

    if not use_demo:
        from app.document_intelligence.agents.document_intelligence_agent import (
            register_document_intelligence_agent,
        )
        from app.experiment_design.agent import register_experiment_design_agent
        from app.hypothesis_generation.agent import register_hypothesis_agent
        from app.knowledge_graph.agents.knowledge_graph_agent import (
            register_knowledge_graph_agent,
        )
        from app.literature.agents.literature_agent import register_literature_agent
        from app.research_gaps.agent import register_research_gap_agent
        from app.scientific_criticism.agent import register_scientific_criticism_agent
        from app.scientific_reasoning.agent import register_scientific_reasoning_agent
        from app.scientific_reporting.agent import register_scientific_reporting_agent
        from app.scientific_simulation.agent import register_scientific_simulation_agent
        from app.scientific_validation.agent import register_scientific_validation_agent

        register_literature_agent(registry)
        register_document_intelligence_agent(registry)
        register_knowledge_graph_agent(registry)
        register_research_gap_agent(registry)
        register_hypothesis_agent(registry)
        register_scientific_reasoning_agent(registry)
        register_experiment_design_agent(registry)
        register_scientific_simulation_agent(registry)
        register_scientific_criticism_agent(registry)
        register_scientific_validation_agent(registry)
        register_scientific_reporting_agent(registry)

    return registry


_global_registry: AgentRegistry | None = None


def get_agent_registry() -> AgentRegistry:
    global _global_registry
    if _global_registry is None:
        _global_registry = build_default_registry()
    return _global_registry
