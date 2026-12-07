from pydantic import Field

from app.schemas.api import CamelModel


class DimensionVector(CamelModel):
    """7-base SI dimensional exponent vector [L, M, T, Theta, I, N, J]."""

    length: float = 0.0
    mass: float = 0.0
    time: float = 0.0
    temperature: float = 0.0
    current: float = 0.0
    amount: float = 0.0
    luminous_intensity: float = 0.0

    def is_dimensionless(self) -> bool:
        return all(
            abs(v) < 1e-9
            for v in (
                self.length,
                self.mass,
                self.time,
                self.temperature,
                self.current,
                self.amount,
                self.luminous_intensity,
            )
        )


class UnitConversionResult(CamelModel):
    original_value: float
    original_unit: str
    target_unit: str
    converted_value: float
    dimension: DimensionVector
    notes: str | None = None


class UnitCheckResult(CamelModel):
    consistent: bool | None = None  # None when units are missing/ambiguous
    status: str  # CONSISTENT | INCONSISTENT | MISSING_UNITS | UNSUPPORTED
    lhs_dimension: DimensionVector | None = None
    rhs_dimension: DimensionVector | None = None
    explanation: str
    warnings: list[str] = Field(default_factory=list)
