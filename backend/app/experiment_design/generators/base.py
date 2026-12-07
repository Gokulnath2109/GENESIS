from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any

from app.experiment_design.schemas.experiment import (
    DesignStatus,
    DownstreamModulePayload,
    ExperimentDesignRecord,
    StudyCategory,
)
from app.experiment_design.schemas.factors import (
    DOEDesignMatrix,
    ExperimentalCondition,
    FactorDefinition,
)
from app.experiment_design.schemas.groups import ReplicationPlan
from app.experiment_design.schemas.request import DesignExperimentRequest
from app.experiment_design.schemas.safety import SafetyReviewStatus
from app.experiment_design.schemas.sample_size import SampleSizeStatus
from app.experiment_design.schemas.variables import (
    ExperimentalVariable,
    ExperimentalVariableRole,
)
from app.experiment_design.services.control_and_randomization_service import (
    ControlAndRandomizationService,
)
from app.experiment_design.services.design_evaluation_service import (
    DesignEvaluationService,
)
from app.experiment_design.services.doe_engine import DOEEngine
from app.experiment_design.services.feasibility_and_safety_service import (
    FeasibilityService,
    SafetyReviewService,
)
from app.experiment_design.services.measurement_and_stats_service import (
    MeasurementPlanService,
    StatisticalPlanService,
)
from app.experiment_design.services.sample_size_service import SampleSizeService
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord


class BaseStudyGenerator(ABC):
    """Base class for all 8 Module 09 study design generators."""

    category: StudyCategory

    def __init__(self) -> None:
        self.doe_engine = DOEEngine()
        self.sample_size_service = SampleSizeService()
        self.control_service = ControlAndRandomizationService()
        self.measurement_service = MeasurementPlanService()
        self.stats_service = StatisticalPlanService()
        self.feasibility_service = FeasibilityService()
        self.safety_service = SafetyReviewService()
        self.evaluation_service = DesignEvaluationService()

    @abstractmethod
    def generate(
        self,
        *,
        request: DesignExperimentRequest,
        hypothesis: HypothesisRecord | None,
        math_analyses: list[ScientificAnalysisRecord],
        variables: list[ExperimentalVariable],
        non_manipulable_factors: list[str],
        mapping_warnings: list[str],
    ) -> ExperimentDesignRecord:
        ...

    def _default_factors(
        self,
        request: DesignExperimentRequest,
        variables: list[ExperimentalVariable],
    ) -> list[FactorDefinition]:
        if request.factors:
            return list(request.factors)
        ivs = [v for v in variables if v.role == ExperimentalVariableRole.INDEPENDENT]
        factors: list[FactorDefinition] = []
        for iv in ivs[:4]:
            factors.append(
                FactorDefinition(
                    factor_id=f"fac_{uuid.uuid4().hex[:8]}",
                    name=iv.name,
                    symbol=iv.symbol,
                    levels=["baseline", "intervention"],
                    unit=iv.unit,
                )
            )
        return factors

    def _conditions_from_matrix(
        self,
        matrix: DOEDesignMatrix,
        replicates: int | None,
    ) -> list[ExperimentalCondition]:
        if not matrix.combinations:
            return [
                ExperimentalCondition(
                    condition_id=f"cond_{uuid.uuid4().hex[:8]}",
                    label="Baseline / Reference",
                    factor_values={},
                    is_control=True,
                    control_type="BASELINE",
                    replicates=replicates,
                ),
                ExperimentalCondition(
                    condition_id=f"cond_{uuid.uuid4().hex[:8]}",
                    label="Experimental Condition",
                    factor_values={},
                    is_control=False,
                    replicates=replicates,
                ),
            ]
        conditions: list[ExperimentalCondition] = []
        for idx, combo in enumerate(matrix.combinations, start=1):
            factor_vals = {k: v for k, v in combo.items() if k not in ("run_order", "point_type")}
            conditions.append(
                ExperimentalCondition(
                    condition_id=f"cond_{uuid.uuid4().hex[:8]}",
                    label=f"Condition {idx}",
                    factor_values=factor_vals,
                    is_control=(idx == 1),
                    control_type="BASELINE" if idx == 1 else None,
                    replicates=replicates,
                )
            )
        return conditions

    def _assemble_record(
        self,
        *,
        request: DesignExperimentRequest,
        hypothesis: HypothesisRecord | None,
        math_analyses: list[ScientificAnalysisRecord],
        variables: list[ExperimentalVariable],
        factors: list[FactorDefinition],
        doe_matrix: DOEDesignMatrix | None,
        conditions: list[ExperimentalCondition],
        title_suffix: str,
        description: str,
        confounders_and_biases: list[str],
        limitations: list[str],
        extra_warnings: list[str],
    ) -> ExperimentDesignRecord:
        research_question = (
            request.research_question
            or (hypothesis.research_question if hypothesis else None)
            or "Investigate the specified experimental relationship."
        )
        domain = hypothesis.domain if hypothesis else request.domain
        hyp_statement = (
            hypothesis.statement
            if hypothesis
            else research_question
        )

        controls = self.control_service.select_controls(self.category, conditions)
        sample_size_plan = self.sample_size_service.estimate(
            request.sample_size_assumptions,
            num_groups=max(2, len(conditions)),
        )
        replicates_per_cond = sample_size_plan.estimated_per_group
        total_units = sample_size_plan.estimated_total
        if replicates_per_cond is not None:
            for c in conditions:
                c.replicates = replicates_per_cond

        replication_plan = ReplicationPlan(
            replicates_per_condition=replicates_per_cond,
            total_experimental_units=total_units,
            unit_definition="Independent experimental unit or simulation run",
            rationale=(
                "Derived from prospective sample-size plan."
                if replicates_per_cond is not None
                else "Replicate count undetermined until sample-size assumptions are supplied."
            ),
        )

        randomization_plan = self.control_service.build_randomization_plan(
            self.category,
            conditions,
            replicates_per_condition=replicates_per_cond or 3,
            seed=request.random_seed,
        )
        measurements = self.measurement_service.build_plan(variables)
        statistical_plan = self.stats_service.build_plan(
            self.category,
            variables,
            hyp_statement,
            sample_size_plan,
            significance_threshold=request.significance_threshold,
        )
        feasibility = self.feasibility_service.assess(
            self.category,
            conditions,
            measurements,
            sample_size_plan,
            request.available_resources,
            request.constraints,
        )
        corpus = f"{research_question} {hyp_statement} {' '.join(v.name for v in variables)}"
        safety_review = self.safety_service.screen(self.category, domain, corpus)

        missing_info = list(feasibility.missing_information)
        if sample_size_plan.status == SampleSizeStatus.INSUFFICIENT_INPUTS:
            for mp in sample_size_plan.missing_parameters:
                if mp not in missing_info:
                    missing_info.append(mp)

        warnings = list(extra_warnings)
        warnings.extend(statistical_plan.warnings)
        warnings.extend(feasibility.warnings)
        if safety_review.safety_status == SafetyReviewStatus.REVIEW_REQUIRED:
            warnings.append("Human safety/ethics review required before execution.")

        assumptions = list(hypothesis.assumptions) if hypothesis else []
        assumptions.append("Design is a proposed experimental plan; no experiment has been executed.")
        falsification = list(hypothesis.falsification_criteria) if hypothesis else [
            "Observed effect direction or magnitude contradicts the stated hypothesis under controlled conditions."
        ]

        if not variables:
            status = DesignStatus.MISSING_VARIABLES
        elif safety_review.safety_status == SafetyReviewStatus.REVIEW_REQUIRED and missing_info:
            status = DesignStatus.PARTIALLY_DESIGNED
        elif missing_info:
            status = DesignStatus.PARTIALLY_DESIGNED
        else:
            status = DesignStatus.DESIGN_COMPLETED

        design_id = f"exp_{uuid.uuid4().hex[:12]}"

        # Downstream handoff payloads for Modules 10, 11, 12
        sim_spec: dict[str, Any] = {
            "design_id": design_id,
            "hypothesis_id": hypothesis.hypothesis_id if hypothesis else None,
            "mathematical_analysis_ids": [a.analysis_id for a in math_analyses],
            "factors": [f.model_dump(mode="json") for f in factors],
            "conditions": [c.model_dump(mode="json") for c in conditions],
            "boundary_conditions": hypothesis.boundary_conditions if hypothesis else [],
            "expected_outputs": [m.outcome_variable for m in measurements],
            "solver_requirements": {
                "equations": [
                    eq.expression for a in math_analyses for eq in a.equations
                ]
            },
        }
        critique_ctx: dict[str, Any] = {
            "design_id": design_id,
            "category": self.category.value,
            "confounders_and_biases": confounders_and_biases,
            "limitations": limitations,
            "sample_size_assumptions": sample_size_plan.assumptions,
            "safety_status": safety_review.safety_status.value,
        }
        validation_spec: dict[str, Any] = {
            "design_id": design_id,
            "hypothesis_id": hypothesis.hypothesis_id if hypothesis else None,
            "execution_status": "PROPOSED_NOT_EXECUTED",
            "expected_measurements": [m.model_dump(mode="json") for m in measurements],
            "planned_analysis": statistical_plan.model_dump(mode="json"),
            "falsification_criteria": falsification,
        }

        record = ExperimentDesignRecord(
            design_id=design_id,
            research_id=request.research_id or (hypothesis.research_id if hypothesis else None),
            hypothesis_id=hypothesis.hypothesis_id if hypothesis else request.hypothesis_id,
            mathematical_analysis_ids=[a.analysis_id for a in math_analyses],
            source_gap_ids=list(hypothesis.source_gap_ids) if hypothesis else [],
            paper_ids=list(hypothesis.paper_ids) if hypothesis else [],
            document_ids=list(hypothesis.document_ids) if hypothesis else [],
            entity_ids=list(hypothesis.entity_ids) if hypothesis else [],
            title=f"{hypothesis.title if hypothesis else research_question[:80]} — {title_suffix}",
            description=description,
            category=self.category,
            status=status,
            research_question=research_question,
            domain=domain,
            primary_objective=f"Test: {hyp_statement}",
            expected_contribution=hypothesis.proposed_relationship if hypothesis else None,
            variables=variables,
            factors=factors,
            conditions=conditions,
            doe_matrix=doe_matrix,
            control_groups=controls,
            randomization_plan=randomization_plan,
            replication_plan=replication_plan,
            sample_size_plan=sample_size_plan,
            measurements=measurements,
            statistical_plan=statistical_plan,
            feasibility=feasibility,
            safety_review=safety_review,
            evaluation=self.evaluation_service.evaluate(
                # temporary placeholder replaced right below
                self._dummy_for_eval(
                    design_id,
                    hypothesis.hypothesis_id if hypothesis else request.hypothesis_id,
                    variables,
                    controls,
                    randomization_plan,
                    measurements,
                    statistical_plan,
                    sample_size_plan,
                    confounders_and_biases,
                    feasibility,
                    safety_review,
                )
            ),
            downstream=DownstreamModulePayload(
                simulation_spec=sim_spec,
                critique_context=critique_ctx,
                validation_spec=validation_spec,
            ),
            assumptions=assumptions,
            confounders_and_biases=confounders_and_biases,
            falsification_criteria=falsification,
            missing_information=missing_info,
            warnings=warnings,
            limitations=limitations,
        )
        record.evaluation = self.evaluation_service.evaluate(record)
        return record

    def _dummy_for_eval(
        self,
        design_id: str,
        hypothesis_id: str | None,
        variables: list[ExperimentalVariable],
        controls: Any,
        randomization_plan: Any,
        measurements: Any,
        statistical_plan: Any,
        sample_size_plan: Any,
        confounders: list[str],
        feasibility: Any,
        safety_review: Any,
    ) -> ExperimentDesignRecord:
        from app.experiment_design.schemas.experiment import DesignScoreBreakdown

        return ExperimentDesignRecord(
            design_id=design_id,
            hypothesis_id=hypothesis_id,
            title="eval",
            description="eval",
            category=self.category,
            status=DesignStatus.PARTIALLY_DESIGNED,
            research_question="eval",
            domain="eval",
            primary_objective="eval",
            variables=variables,
            control_groups=controls,
            randomization_plan=randomization_plan,
            measurements=measurements,
            statistical_plan=statistical_plan,
            sample_size_plan=sample_size_plan,
            confounders_and_biases=confounders,
            feasibility=feasibility,
            safety_review=safety_review,
            evaluation=DesignScoreBreakdown(
                hypothesis_alignment=0.0,
                scientific_suitability=0.0,
                internal_validity=0.0,
                measurement_quality=0.0,
                statistical_appropriateness=0.0,
                replication_adequacy=0.0,
                confounder_management=0.0,
                reproducibility=0.0,
                feasibility_score=0.0,
                safety_readiness=0.0,
                overall_design_score=0.0,
                formula_explanation="placeholder",
            ),
        )
