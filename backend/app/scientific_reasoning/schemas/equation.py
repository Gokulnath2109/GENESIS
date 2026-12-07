from enum import StrEnum

from pydantic import Field

from app.schemas.api import CamelModel


class EquationType(StrEnum):
    ALGEBRAIC = "ALGEBRAIC"
    DIFFERENTIAL = "DIFFERENTIAL"
    INTEGRAL = "INTEGRAL"
    STATISTICAL = "STATISTICAL"
    EMPIRICAL = "EMPIRICAL"
    CONSTRAINT = "CONSTRAINT"
    CONSTITUTIVE = "CONSTITUTIVE"
    CONSERVATION = "CONSERVATION"


class EquationProvenance(StrEnum):
    USER_SUPPLIED = "USER_SUPPLIED"
    LITERATURE_SOURCED = "LITERATURE_SOURCED"
    HYPOTHESIS_DERIVED = "HYPOTHESIS_DERIVED"
    SYMBOLICALLY_DERIVED = "SYMBOLICALLY_DERIVED"
    MODEL_ASSUMPTION = "MODEL_ASSUMPTION"


class ScientificEquation(CamelModel):
    equation_id: str | None = None
    name: str
    description: str | None = None
    expression: str = Field(min_length=1, max_length=500)
    lhs: str | None = None
    rhs: str | None = None
    symbols: list[str] = Field(default_factory=list)
    applicability_conditions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    provenance: EquationProvenance = EquationProvenance.USER_SUPPLIED
    source_reference: str | None = None
    equation_type: EquationType = EquationType.ALGEBRAIC
    validation_status: str = "unverified"
