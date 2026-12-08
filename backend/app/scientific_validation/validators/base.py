from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.experiment_design.schemas.experiment import ExperimentDesignRecord
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_criticism.schemas.review import ScientificReviewRecord
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord
from app.scientific_simulation.schemas.simulation_result import SimulationJobRecord
from app.scientific_validation.schemas.enums import ValidationLevel, ValidationTargetType
from app.scientific_validation.schemas.validation import (
    CriterionResult,
    ScientificClaimInput,
    StatisticalDataInput,
)


@dataclass(frozen=True)
class ValidationContext:
    validation_id: str
    target_type: ValidationTargetType
    target_id: str
    scope: str
    claims: tuple[ScientificClaimInput, ...] = field(default_factory=tuple)
    hypotheses: tuple[HypothesisRecord, ...] = field(default_factory=tuple)
    math_analyses: tuple[ScientificAnalysisRecord, ...] = field(default_factory=tuple)
    experiments: tuple[ExperimentDesignRecord, ...] = field(default_factory=tuple)
    simulations: tuple[SimulationJobRecord, ...] = field(default_factory=tuple)
    reviews: tuple[ScientificReviewRecord, ...] = field(default_factory=tuple)
    statistical_inputs: tuple[StatisticalDataInput, ...] = field(default_factory=tuple)
    experimental_observations: dict[str, list[float]] | None = None
    context_warnings: tuple[str, ...] = field(default_factory=tuple)


class BaseValidator(ABC):
    """Base interface for independent Module 12 level validators."""

    level: ValidationLevel

    @abstractmethod
    def validate(self, ctx: ValidationContext) -> list[CriterionResult]:
        ...
