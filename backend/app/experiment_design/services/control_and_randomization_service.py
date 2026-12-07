from __future__ import annotations

import random
import uuid
from typing import Any

from app.experiment_design.config import get_experiment_design_config
from app.experiment_design.schemas.experiment import StudyCategory
from app.experiment_design.schemas.factors import ExperimentalCondition
from app.experiment_design.schemas.groups import (
    BlindingLevel,
    ControlGroupSpec,
    ControlType,
    RandomizationMethod,
    RandomizationPlan,
)


class ControlAndRandomizationService:
    """Selects appropriate control/comparison structures and reproducible randomization plans."""

    def select_controls(
        self,
        category: StudyCategory,
        conditions: list[ExperimentalCondition],
    ) -> list[ControlGroupSpec]:
        if category == StudyCategory.OBSERVATIONAL_STUDY:
            return []

        if category == StudyCategory.COMPUTATIONAL_EXPERIMENT:
            return [
                ControlGroupSpec(
                    group_id=f"ctrl_{uuid.uuid4().hex[:8]}",
                    name="Baseline / Reference Model Configuration",
                    control_type=ControlType.BENCHMARK_METHOD,
                    rationale="Provides a deterministic baseline simulation reference for comparison.",
                    conditions=conditions[0].factor_values if conditions else {},
                )
            ]

        if category == StudyCategory.REPRODUCIBILITY_STUDY:
            return [
                ControlGroupSpec(
                    group_id=f"ctrl_{uuid.uuid4().hex[:8]}",
                    name="Original Protocol Reference Condition",
                    control_type=ControlType.REFERENCE_MATERIAL,
                    rationale="Replicates the original study baseline conditions to isolate protocol deviations.",
                    conditions=conditions[0].factor_values if conditions else {},
                )
            ]

        controls = [
            ControlGroupSpec(
                group_id=f"ctrl_{uuid.uuid4().hex[:8]}",
                name="Baseline / Negative Control",
                control_type=ControlType.BASELINE,
                rationale="Establishes baseline response under standard/untreated reference conditions.",
                conditions=conditions[0].factor_values if conditions else {},
            )
        ]
        if category == StudyCategory.COMPARATIVE_STUDY:
            controls.append(
                ControlGroupSpec(
                    group_id=f"ctrl_{uuid.uuid4().hex[:8]}",
                    name="Benchmark Reference Group",
                    control_type=ControlType.BENCHMARK_METHOD,
                    rationale="Provides a fair benchmark comparator across tested candidates.",
                    conditions={},
                )
            )
        return controls

    def build_randomization_plan(
        self,
        category: StudyCategory,
        conditions: list[ExperimentalCondition],
        replicates_per_condition: int = 3,
        seed: int | None = None,
    ) -> RandomizationPlan:
        if category in (StudyCategory.OBSERVATIONAL_STUDY, StudyCategory.COMPUTATIONAL_EXPERIMENT):
            return RandomizationPlan(
                method=RandomizationMethod.NOT_APPLICABLE,
                seed=None,
                blinding=BlindingLevel.NOT_APPLICABLE,
                blinding_limitations=[
                    f"Randomization and blinding are not applicable to {category.value} designs."
                ],
                allocation_preview=[],
                concealment_notes="Not applicable for observational or deterministic computational designs.",
            )

        effective_seed = seed if seed is not None else get_experiment_design_config().default_random_seed
        rng = random.Random(effective_seed)

        method = (
            RandomizationMethod.FACTORIAL
            if category == StudyCategory.FACTORIAL_DESIGN
            else RandomizationMethod.BLOCK
        )

        # Build reproducible block-randomized allocation preview (bounded to first 12 units)
        labels = [c.label for c in conditions] or ["Treatment", "Control"]
        allocation: list[dict[str, Any]] = []
        unit_num = 1
        for block_idx in range(1, min(replicates_per_condition, 4) + 1):
            block_labels = list(labels)
            rng.shuffle(block_labels)
            for lbl in block_labels:
                allocation.append(
                    {
                        "unit_index": unit_num,
                        "block": block_idx,
                        "assigned_condition": lbl,
                    }
                )
                unit_num += 1
                if len(allocation) >= 12:
                    break
            if len(allocation) >= 12:
                break

        return RandomizationPlan(
            method=method,
            seed=effective_seed,
            blinding=BlindingLevel.SINGLE_BLIND,
            blinding_limitations=[
                "Blinding feasibility depends on physical apparatus and operator roles; verify locally."
            ],
            allocation_preview=allocation,
            concealment_notes=(
                f"Reproducible assignment preview generated with Python random.Random(seed={effective_seed}). "
                "Conceal allocation sequence until unit enrollment."
            ),
        )
