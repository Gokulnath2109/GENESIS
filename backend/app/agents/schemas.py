from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class AgentCapability(StrEnum):
    RESEARCH_COORDINATION = "research_coordination"
    LITERATURE_RETRIEVAL = "literature_retrieval"
    DOCUMENT_INTELLIGENCE = "document_intelligence"
    KNOWLEDGE_GRAPH_CONSTRUCTION = "knowledge_graph_construction"
    RESEARCH_GAP_IDENTIFICATION = "research_gap_identification"
    HYPOTHESIS_GENERATION = "hypothesis_generation"
    MATHEMATICAL_REASONING = "mathematical_reasoning"
    EXPERIMENT_DESIGN = "experiment_design"
    COMPUTATIONAL_SIMULATION = "computational_simulation"
    SCIENTIFIC_CRITIQUE = "scientific_critique"
    EVIDENCE_VALIDATION = "evidence_validation"
    REPORT_SYNTHESIS = "report_synthesis"


class ExecutionLimits(BaseModel):
    timeout_seconds: float = 30.0
    max_retries: int = 2
    max_concurrency: int = 2


class AgentMetadata(BaseModel):
    agent_id: str
    name: str
    description: str
    agent_type: str
    capabilities: list[AgentCapability]
    version: str = "0.1.0"
    is_available: bool = True
    is_demo: bool = False
    allowed_tools: list[str] = Field(default_factory=list)
    execution_limits: ExecutionLimits = Field(default_factory=ExecutionLimits)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)


class AgentTaskInput(BaseModel):
    workflow_id: str
    research_id: str
    task_id: str
    task_name: str
    description: str
    domain: str
    research_question: str
    upstream_outputs: dict[str, Any] = Field(default_factory=dict)
    parameters: dict[str, Any] = Field(default_factory=dict)


class AgentTaskOutput(BaseModel):
    task_id: str
    agent_id: str
    status: str = "completed"
    is_demo_output: bool = False
    summary: str
    structured_data: dict[str, Any] = Field(default_factory=dict)
    requires_human_review: bool = False
    review_reason: str | None = None


class AgentHealthStatus(BaseModel):
    agent_id: str
    healthy: bool
    is_demo: bool
    message: str
