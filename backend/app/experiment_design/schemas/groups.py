from enum import StrEnum
from typing import Any

from pydantic import Field

from app.schemas.api import CamelModel


class ControlType(StrEnum):
    POSITIVE = "POSITIVE"
    NEGATIVE = "NEGATIVE"
    BASELINE = "BASELINE"
    UNTREATED = "UNTREATED"
    PLACEBO = "PLACEBO"
    REFERENCE_MATERIAL = "REFERENCE_MATERIAL"
    BENCHMARK_METHOD = "BENCHMARK_METHOD"
    NONE_APPLICABLE = "NONE_APPLICABLE"


class ControlGroupSpec(CamelModel):
    group_id: str
    name: str
    control_type: ControlType
    rationale: str
    conditions: dict[str, Any] = Field(default_factory=dict)


class RandomizationMethod(StrEnum):
    SIMPLE = "SIMPLE"
    BLOCK = "BLOCK"
    STRATIFIED = "STRATIFIED"
    CLUSTER = "CLUSTER"
    FACTORIAL = "FACTORIAL"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class BlindingLevel(StrEnum):
    OPEN_LABEL = "OPEN_LABEL"
    SINGLE_BLIND = "SINGLE_BLIND"
    DOUBLE_BLIND = "DOUBLE_BLIND"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class RandomizationPlan(CamelModel):
    method: RandomizationMethod = RandomizationMethod.NOT_APPLICABLE
    seed: int | None = None
    blinding: BlindingLevel = BlindingLevel.NOT_APPLICABLE
    blinding_limitations: list[str] = Field(default_factory=list)
    allocation_preview: list[dict[str, Any]] = Field(default_factory=list)
    concealment_notes: str = "Randomization plan only; no experiment has been executed."


class ReplicationPlan(CamelModel):
    replicates_per_condition: int | None = None
    total_experimental_units: int | None = None
    unit_definition: str = "Experimental unit"
    rationale: str
