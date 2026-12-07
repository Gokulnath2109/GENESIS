from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.experiment_design.exceptions import InsufficientHypothesisError
from app.experiment_design.generators import STUDY_GENERATORS
from app.experiment_design.schemas.experiment import (
    DesignStatus,
    DesignVersionEntry,
    ExperimentDesignRecord,
    StudyCategory,
)
from app.experiment_design.schemas.request import (
    DesignExperimentRequest,
    RefineDesignRequest,
)
from app.experiment_design.schemas.response import DesignExperimentResponse
from app.experiment_design.services.design_evaluation_service import (
    DesignEvaluationService,
)
from app.experiment_design.services.measurement_and_stats_service import (
    MeasurementPlanService,
    StatisticalPlanService,
)
from app.experiment_design.services.sample_size_service import SampleSizeService
from app.experiment_design.services.variable_mapping_service import (
    VariableMappingService,
)
from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord


class ExperimentDesignService:
    """Orchestrates context retrieval, variable mapping, candidate generation, ranking, and refinement."""

    def __init__(
        self,
        hypothesis_repo: HypothesisRepository | None = None,
        analysis_repo: AnalysisRepository | None = None,
        variable_mapper: VariableMappingService | None = None,
    ) -> None:
        self.hypothesis_repo = hypothesis_repo or HypothesisRepository()
        self.analysis_repo = analysis_repo or AnalysisRepository()
        self.variable_mapper = variable_mapper or VariableMappingService()

    async def generate_designs(
        self,
        request: DesignExperimentRequest,
        db: AsyncSession | None = None,
    ) -> DesignExperimentResponse:
        hypothesis: HypothesisRecord | None = None
        if request.hypothesis_id and db is not None:
            hypothesis = await self.hypothesis_repo.get_hypothesis(db, request.hypothesis_id)

        math_analyses: list[ScientificAnalysisRecord] = []
        if request.mathematical_analysis_ids and db is not None:
            for aid in request.mathematical_analysis_ids:
                math_analyses.append(await self.analysis_repo.get_analysis(db, aid))

        if hypothesis is None and not request.research_question and not request.variables:
            raise InsufficientHypothesisError(
                "Provide a hypothesis_id, research_question, or explicit experimental variables."
            )

        mapping = self.variable_mapper.map_variables(
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            user_variables=request.variables,
            is_observational_only=request.is_observational_only,
        )

        if not mapping.mapped_variables:
            return DesignExperimentResponse(
                status=DesignStatus.MISSING_VARIABLES,
                total_candidates=0,
                designs=[],
                missing_information=["independent_and_dependent_variables"],
                warnings=mapping.warnings,
            )

        categories = self._select_categories(
            request=request,
            non_manipulable=mapping.non_manipulable_factors,
            math_analyses=math_analyses,
        )

        designs: list[ExperimentDesignRecord] = []
        for cat in categories[: request.max_candidates]:
            generator = STUDY_GENERATORS[cat]
            rec = generator.generate(
                request=request,
                hypothesis=hypothesis,
                math_analyses=math_analyses,
                variables=mapping.mapped_variables,
                non_manipulable_factors=mapping.non_manipulable_factors,
                mapping_warnings=mapping.warnings,
            )
            designs.append(rec)

        designs.sort(key=lambda d: d.evaluation.overall_design_score, reverse=True)
        top_status = designs[0].status if designs else DesignStatus.INSUFFICIENT_HYPOTHESIS
        combined_missing = sorted({m for d in designs for m in d.missing_information})
        combined_warnings = list(dict.fromkeys(w for d in designs for w in d.warnings))

        return DesignExperimentResponse(
            status=top_status,
            total_candidates=len(designs),
            designs=designs,
            missing_information=combined_missing,
            warnings=combined_warnings,
        )

    def refine_design(
        self,
        existing: ExperimentDesignRecord,
        request: RefineDesignRequest,
        updated_by: str = "system",
    ) -> ExperimentDesignRecord:
        refined = existing.model_copy(deep=True)
        refined.version = existing.version + 1
        refined.updated_at = datetime.now(UTC)

        if request.additional_variables:
            existing_names = {v.name.lower() for v in refined.variables}
            for v in request.additional_variables:
                if v.name.lower() not in existing_names:
                    refined.variables.append(v)
                    existing_names.add(v.name.lower())
            refined.measurements = MeasurementPlanService().build_plan(refined.variables)

        if request.factors:
            refined.factors = list(request.factors)

        if request.sample_size_assumptions is not None:
            refined.sample_size_plan = SampleSizeService().estimate(
                request.sample_size_assumptions,
                num_groups=max(2, len(refined.conditions)),
            )

        if request.significance_threshold is not None and refined.statistical_plan is not None:
            refined.statistical_plan = StatisticalPlanService().build_plan(
                refined.category,
                refined.variables,
                refined.primary_objective,
                refined.sample_size_plan,
                significance_threshold=request.significance_threshold,
            )

        refined.evaluation = DesignEvaluationService().evaluate(refined)
        refined.version_history.append(
            DesignVersionEntry(
                version=refined.version,
                change_summary=request.change_summary,
                updated_by=updated_by,
            )
        )
        return refined

    @staticmethod
    def _select_categories(
        *,
        request: DesignExperimentRequest,
        non_manipulable: list[str],
        math_analyses: list[ScientificAnalysisRecord],
    ) -> list[StudyCategory]:
        if request.preferred_categories:
            return request.preferred_categories

        selected: list[StudyCategory] = []
        if request.is_observational_only or non_manipulable:
            selected.append(StudyCategory.OBSERVATIONAL_STUDY)
        if request.factors and len(request.factors) >= 2:
            selected.append(StudyCategory.FACTORIAL_DESIGN)
        if math_analyses:
            selected.append(StudyCategory.COMPUTATIONAL_EXPERIMENT)
        if StudyCategory.CONTROLLED_EXPERIMENT not in selected and not request.is_observational_only:
            selected.append(StudyCategory.CONTROLLED_EXPERIMENT)
        if StudyCategory.COMPARATIVE_STUDY not in selected:
            selected.append(StudyCategory.COMPARATIVE_STUDY)
        return selected
