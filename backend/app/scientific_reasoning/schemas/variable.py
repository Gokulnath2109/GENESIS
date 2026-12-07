from enum import StrEnum
from typing import Literal

from pydantic import Field

from app.schemas.api import CamelModel


class VariableRole(StrEnum):
    INDEPENDENT = "INDEPENDENT"
    DEPENDENT = "DEPENDENT"
    CONTROL = "CONTROL"
    CONFOUNDING = "CONFOUNDING"
    MEDIATING = "MEDIATING"
    MODERATING = "MODERATING"
    MODEL_PARAMETER = "MODEL_PARAMETER"
    CONSTANT = "CONSTANT"


class ScientificVariable(CamelModel):
    variable_id: str | None = None
    symbol: str = Field(min_length=1, max_length=32)
    name: str
    description: str | None = None
    quantity: str | None = None
    data_type: Literal["float", "int", "vector", "matrix"] = "float"
    unit: str | None = None
    value: float | None = None
    value_range: tuple[float, float] | None = None
    uncertainty: float | None = Field(default=None, ge=0.0)
    role: VariableRole = VariableRole.MODEL_PARAMETER
    source: str | None = None
    value_origin: Literal["measured", "estimated", "assumed", "derived", "user_provided", "literature_derived"] = "user_provided"


class ModelAssumption(CamelModel):
    description: str
    mathematical_consequence: str | None = None
    justification: str | None = None
    source: str | None = None
    scope: str | None = None
    origin: Literal["user_supplied", "literature_supported", "inferred"] = "user_supplied"
