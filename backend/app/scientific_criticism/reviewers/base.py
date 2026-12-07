from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.experiment_design.schemas.experiment import ExperimentDesignRecord
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_criticism.schemas.criticism import (
    AlternativeExplanationRecord,
    ArgumentRecord,
    CriticismRecord,
)
from app.scientific_criticism.schemas.enums import ReviewerRole, ReviewTargetType
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord
from app.scientific_simulation.schemas.simulation_result import SimulationJobRecord

_INJECTION_RE = re.compile(
    r"(ignore\s+previous\s+instructions|system\s*:|assistant\s*:|<\|.*?\|>|```\s*system)",
    re.IGNORECASE,
)


def sanitize_untrusted_text(text: str, max_len: int = 240) -> str:
    """Strips prompt-injection patterns and control chars; treats all scientific text strictly as data."""
    cleaned = "".join(ch for ch in text if ch >= " " or ch in "\t")
    cleaned = _INJECTION_RE.sub("[filtered-directive]", cleaned).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


@dataclass(frozen=True)
class ReviewContext:
    target_type: ReviewTargetType
    target_id: str
    domain: str
    hypotheses: tuple[HypothesisRecord, ...] = field(default_factory=tuple)
    math_analyses: tuple[ScientificAnalysisRecord, ...] = field(default_factory=tuple)
    experiments: tuple[ExperimentDesignRecord, ...] = field(default_factory=tuple)
    simulations: tuple[SimulationJobRecord, ...] = field(default_factory=tuple)
    context_warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass
class ReviewerOutput:
    criticisms: list[CriticismRecord] = field(default_factory=list)
    arguments: list[ArgumentRecord] = field(default_factory=list)
    alternative_explanations: list[AlternativeExplanationRecord] = field(default_factory=list)


class BaseReviewer(ABC):
    """Base interface for independent scientific reviewers."""

    role: ReviewerRole

    @abstractmethod
    def review(self, ctx: ReviewContext) -> ReviewerOutput:
        ...
