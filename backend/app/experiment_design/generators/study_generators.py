from __future__ import annotations

from app.experiment_design.generators.base import BaseStudyGenerator
from app.experiment_design.schemas.experiment import (
    ExperimentDesignRecord,
    StudyCategory,
)
from app.experiment_design.schemas.factors import DOEDesignMatrix
from app.experiment_design.schemas.request import DesignExperimentRequest
from app.experiment_design.schemas.variables import ExperimentalVariable
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord


class ControlledExperimentGenerator(BaseStudyGenerator):
    category = StudyCategory.CONTROLLED_EXPERIMENT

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
        factors = self._default_factors(request, variables)
        matrix = self.doe_engine.build_matrix(factors[:2], method="full_factorial") if factors else None
        conditions = self._conditions_from_matrix(matrix or DOEDesignMatrix(), None)
        warnings = list(mapping_warnings)
        if non_manipulable_factors:
            warnings.append(
                f"Controlled manipulation may not be valid for non-manipulable variables: {', '.join(non_manipulable_factors)}."
            )
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=factors,
            doe_matrix=matrix,
            conditions=conditions,
            title_suffix="Controlled Experiment",
            description="Deliberately manipulates independent factor(s) against a baseline/control condition.",
            confounders_and_biases=[
                "Unmeasured environmental drift or operator bias; controlling selected variables does not eliminate all confounding."
            ],
            limitations=[
                "Laboratory/controlled conditions may constrain external generalizability.",
                "Proposed design only; not an executed experiment.",
            ],
            extra_warnings=warnings,
        )


class ObservationalStudyGenerator(BaseStudyGenerator):
    category = StudyCategory.OBSERVATIONAL_STUDY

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
        conditions = self._conditions_from_matrix(DOEDesignMatrix(), None)
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=[],
            doe_matrix=None,
            conditions=conditions,
            title_suffix="Observational Study",
            description="Observes exposure and outcome variables without deliberate treatment assignment.",
            confounders_and_biases=[
                "Selection bias, unmeasured confounding, and reverse-causation risk.",
                "Missing-data bias across observational strata.",
            ],
            limitations=[
                "Observational associations cannot establish causal efficacy without stronger identification assumptions."
            ],
            extra_warnings=list(mapping_warnings),
        )


class ComparativeStudyGenerator(BaseStudyGenerator):
    category = StudyCategory.COMPARATIVE_STUDY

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
        factors = self._default_factors(request, variables)
        matrix = self.doe_engine.build_matrix(factors[:1], method="full_factorial") if factors else None
        conditions = self._conditions_from_matrix(matrix or DOEDesignMatrix(), None)
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=factors,
            doe_matrix=matrix,
            conditions=conditions,
            title_suffix="Comparative Study",
            description="Head-to-head comparison of candidate materials, methods, or models under matched conditions.",
            confounders_and_biases=[
                "Asymmetric tuning or unequal baseline calibration across compared groups."
            ],
            limitations=["Fair comparison requires identical environmental/operating conditions across groups."],
            extra_warnings=list(mapping_warnings),
        )


class FactorialDesignGenerator(BaseStudyGenerator):
    category = StudyCategory.FACTORIAL_DESIGN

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
        factors = self._default_factors(request, variables)
        method = "fractional_factorial" if request.allow_fractional_factorial else "full_factorial"
        matrix = self.doe_engine.build_matrix(
            factors,
            method=method,
            allow_fractional=request.allow_fractional_factorial,
        )
        conditions = self._conditions_from_matrix(matrix, None)
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=factors,
            doe_matrix=matrix,
            conditions=conditions,
            title_suffix="Factorial DOE Design",
            description="Structured factorial combination matrix evaluating main effects and estimable interactions.",
            confounders_and_biases=[
                matrix.alias_disclosure or "Run-order drift; mitigate via block randomization."
            ],
            limitations=list(matrix.limitations) + ["Bounded by configured max_factors and max_combinations."],
            extra_warnings=list(mapping_warnings),
        )


class LongitudinalStudyGenerator(BaseStudyGenerator):
    category = StudyCategory.LONGITUDINAL_STUDY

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
        conditions = self._conditions_from_matrix(DOEDesignMatrix(), None)
        warnings = list(mapping_warnings)
        warnings.append(
            "Observation schedule and follow-up intervals must be supplied by the researcher; GENESIS does not invent schedules."
        )
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=[],
            doe_matrix=None,
            conditions=conditions,
            title_suffix="Longitudinal Repeated-Measures Study",
            description="Tracks repeated measurements on the same experimental units over time.",
            confounders_and_biases=[
                "Participant/unit attrition, time-dependent confounding, and instrument drift over follow-up."
            ],
            limitations=["Requires explicit user-supplied observation schedule and repeated-measures correlation model."],
            extra_warnings=warnings,
        )


class ComputationalExperimentGenerator(BaseStudyGenerator):
    category = StudyCategory.COMPUTATIONAL_EXPERIMENT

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
        factors = self._default_factors(request, variables)
        matrix = self.doe_engine.build_matrix(factors, method="full_factorial") if factors else None
        conditions = self._conditions_from_matrix(matrix or DOEDesignMatrix(), None)
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=factors,
            doe_matrix=matrix,
            conditions=conditions,
            title_suffix="Computational Simulation Design",
            description="Structured parameter sweep and numerical solver specification prepared for Module 10.",
            confounders_and_biases=[
                "Discretization error, solver tolerance sensitivity, and unvalidated model assumptions."
            ],
            limitations=[
                "Computational experiment only; does not execute full simulation or replace physical validation."
            ],
            extra_warnings=list(mapping_warnings),
        )


class ReproducibilityStudyGenerator(BaseStudyGenerator):
    category = StudyCategory.REPRODUCIBILITY_STUDY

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
        factors = self._default_factors(request, variables)
        matrix = self.doe_engine.build_matrix(factors[:2], method="full_factorial") if factors else None
        conditions = self._conditions_from_matrix(matrix or DOEDesignMatrix(), None)
        warnings = list(mapping_warnings)
        if not request.original_study_reference:
            warnings.append("No original_study_reference supplied; document target study metadata before execution.")
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=factors,
            doe_matrix=matrix,
            conditions=conditions,
            title_suffix="Independent Reproducibility Study",
            description=(
                f"Reproducibility protocol targeting reference: "
                f"{request.original_study_reference or 'unspecified original study'}."
            ),
            confounders_and_biases=[
                "Protocol drift, batch differences, and analytical pipeline discrepancies."
            ],
            limitations=[
                "Designing a reproducibility study does not imply the original finding has been reproduced."
            ],
            extra_warnings=warnings,
        )


class OptimizationDesignGenerator(BaseStudyGenerator):
    category = StudyCategory.OPTIMIZATION_DESIGN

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
        factors = self._default_factors(request, variables)
        numeric_factors = [
            f for f in factors if all(isinstance(lv, (int, float)) for lv in f.levels) and len(f.levels) >= 2
        ]
        if numeric_factors:
            matrix = self.doe_engine.build_matrix(numeric_factors, method="response_surface")
        elif factors:
            matrix = self.doe_engine.build_matrix(factors, method="one_factor_at_a_time")
        else:
            matrix = None
        conditions = self._conditions_from_matrix(matrix or DOEDesignMatrix(), None)
        return self._assemble_record(
            request=request,
            hypothesis=hypothesis,
            math_analyses=math_analyses,
            variables=variables,
            factors=factors,
            doe_matrix=matrix,
            conditions=conditions,
            title_suffix="Optimization / Response-Surface Design",
            description="Explores factor ranges to locate candidate optimal operating conditions requiring experimental confirmation.",
            confounders_and_biases=[
                "Model extrapolation outside sampled factor bounds."
            ],
            limitations=[
                "A mathematical or response-surface optimum is not an experimentally verified optimum until confirmation runs succeed."
            ],
            extra_warnings=list(mapping_warnings),
        )


STUDY_GENERATORS: dict[StudyCategory, BaseStudyGenerator] = {
    StudyCategory.CONTROLLED_EXPERIMENT: ControlledExperimentGenerator(),
    StudyCategory.OBSERVATIONAL_STUDY: ObservationalStudyGenerator(),
    StudyCategory.COMPARATIVE_STUDY: ComparativeStudyGenerator(),
    StudyCategory.FACTORIAL_DESIGN: FactorialDesignGenerator(),
    StudyCategory.LONGITUDINAL_STUDY: LongitudinalStudyGenerator(),
    StudyCategory.COMPUTATIONAL_EXPERIMENT: ComputationalExperimentGenerator(),
    StudyCategory.REPRODUCIBILITY_STUDY: ReproducibilityStudyGenerator(),
    StudyCategory.OPTIMIZATION_DESIGN: OptimizationDesignGenerator(),
}
