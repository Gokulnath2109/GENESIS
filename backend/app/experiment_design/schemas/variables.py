from enum import StrEnum
from typing import Literal

from pydantic import Field

from app.schemas.api import CamelModel


class ExperimentalVariableRole(StrEnum):
    INDEPENDENT = "INDEPENDENT"
    DEPENDENT = "DEPENDENT"
    CONTROL = "CONTROL"
    CONFOUNDING = "CONFOUNDING"
    MEDIATING = "MEDIATING"
    MODERATING = "MODERATING"
    BLOCKING = "BLOCKING"
    NUISANCE = "NUISANCE"
    MODEL_PARAMETER = "MODEL_PARAMETER"


class ExperimentalVariable(CamelModel):
    variable_id: str
    name: str
    symbol: str | None = None
    description: str | None = None
    role: ExperimentalVariableRole
    unit: str | None = None
    data_type: Literal["float", "int", "categorical", "boolean", "time_series", "unknown"] = "unknown"
    measurement_method: str | None = None
    value_range: str | None = None
    is_manipulable: bool = False
    provenance: str = "hypothesis"
    value_origin: Literal["measured", "estimated", "assumed", "user_supplied", "unknown"] = "unknown"


class VariableMappingResult(CamelModel):
    mapped_variables: list[ExperimentalVariable] = Field(default_factory=list)
    unmapped_variables: list[str] = Field(default_factory=list)
    non_manipulable_factors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
