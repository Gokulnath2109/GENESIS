from __future__ import annotations

import uuid

from app.experiment_design.schemas.variables import (
    ExperimentalVariable,
    ExperimentalVariableRole,
    VariableMappingResult,
)
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord

_NON_MANIPULABLE_KEYWORDS = {
    "age",
    "sex",
    "gender",
    "ethnicity",
    "genotype",
    "patient",
    "historical",
    "year",
    "climate",
    "latitude",
}


class VariableMappingService:
    """Maps Module 07 hypothesis variables, Module 08 model variables, and user variables into experimental roles."""

    def map_variables(
        self,
        hypothesis: HypothesisRecord | None,
        math_analyses: list[ScientificAnalysisRecord],
        user_variables: list[ExperimentalVariable],
        is_observational_only: bool = False,
    ) -> VariableMappingResult:
        mapped: list[ExperimentalVariable] = list(user_variables)
        seen_names = {v.name.strip().lower() for v in mapped}
        unmapped: list[str] = []
        non_manipulable: list[str] = []
        warnings: list[str] = []

        if hypothesis is not None:
            for hv in hypothesis.variables:
                key = hv.name.strip().lower()
                if key in seen_names:
                    continue
                role = self._map_hypothesis_role(hv.role)
                manipulable = self._is_manipulable(hv.name, role, is_observational_only)
                if role == ExperimentalVariableRole.INDEPENDENT and not manipulable:
                    non_manipulable.append(hv.name)
                    warnings.append(
                        f"Independent variable '{hv.name}' may not be experimentally manipulable; "
                        "consider an observational or quasi-experimental design."
                    )
                mapped.append(
                    ExperimentalVariable(
                        variable_id=f"var_{uuid.uuid4().hex[:8]}",
                        name=hv.name,
                        description=hv.description,
                        role=role,
                        unit=hv.unit,
                        value_range=hv.value_range,
                        is_manipulable=manipulable,
                        provenance=f"hypothesis:{hypothesis.hypothesis_id}",
                        value_origin="unknown",
                    )
                )
                seen_names.add(key)

        for analysis in math_analyses:
            for sv in analysis.variables:
                key = sv.name.strip().lower()
                if key in seen_names or (sv.symbol and sv.symbol.lower() in seen_names):
                    continue
                role = ExperimentalVariableRole.MODEL_PARAMETER
                mapped.append(
                    ExperimentalVariable(
                        variable_id=f"var_{uuid.uuid4().hex[:8]}",
                        name=sv.name,
                        symbol=sv.symbol,
                        description=sv.description,
                        role=role,
                        unit=sv.unit,
                        data_type="float" if sv.data_type in ("float", "int") else "unknown",
                        is_manipulable=False,
                        provenance=f"math_analysis:{analysis.analysis_id}",
                        value_origin="estimated" if sv.value is not None else "unknown",
                    )
                )
                seen_names.add(key)

        if not mapped:
            warnings.append("No experimental variables could be mapped from the hypothesis or request.")
            unmapped.append("independent_and_dependent_variables")

        has_iv = any(v.role == ExperimentalVariableRole.INDEPENDENT for v in mapped)
        has_dv = any(v.role == ExperimentalVariableRole.DEPENDENT for v in mapped)
        if mapped and not has_iv:
            warnings.append("No explicit independent variable identified.")
        if mapped and not has_dv:
            warnings.append("No explicit dependent/outcome variable identified.")

        return VariableMappingResult(
            mapped_variables=mapped,
            unmapped_variables=unmapped,
            non_manipulable_factors=non_manipulable,
            warnings=warnings,
        )

    @staticmethod
    def _map_hypothesis_role(role: str) -> ExperimentalVariableRole:
        mapping = {
            "independent": ExperimentalVariableRole.INDEPENDENT,
            "dependent": ExperimentalVariableRole.DEPENDENT,
            "control": ExperimentalVariableRole.CONTROL,
            "confounding": ExperimentalVariableRole.CONFOUNDING,
            "mediating": ExperimentalVariableRole.MEDIATING,
            "moderating": ExperimentalVariableRole.MODERATING,
        }
        return mapping.get(role.lower(), ExperimentalVariableRole.MODEL_PARAMETER)

    @staticmethod
    def _is_manipulable(
        name: str, role: ExperimentalVariableRole, is_observational_only: bool
    ) -> bool:
        if is_observational_only or role != ExperimentalVariableRole.INDEPENDENT:
            return False
        lowered = name.lower()
        return not any(kw in lowered for kw in _NON_MANIPULABLE_KEYWORDS)
