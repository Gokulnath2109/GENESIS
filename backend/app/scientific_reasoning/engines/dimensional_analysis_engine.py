import ast
from dataclasses import dataclass

from app.scientific_reasoning.engines.symbolic_engine import validate_safe_ast
from app.scientific_reasoning.exceptions import (
    DimensionalMismatchError,
    InvalidUnitError,
)
from app.scientific_reasoning.schemas.units import (
    DimensionVector,
    UnitCheckResult,
    UnitConversionResult,
)


@dataclass(frozen=True)
class UnitDef:
    symbol: str
    scale_to_si: float
    dimension: DimensionVector
    offset_to_si: float = 0.0


def _dim(
    L: float = 0,
    M: float = 0,
    T: float = 0,
    Theta: float = 0,
    I: float = 0,  # noqa: E741
    N: float = 0,
    J: float = 0,
) -> DimensionVector:
    return DimensionVector(
        length=L,
        mass=M,
        time=T,
        temperature=Theta,
        current=I,
        amount=N,
        luminous_intensity=J,
    )


UNIT_REGISTRY: dict[str, UnitDef] = {
    "1": UnitDef("1", 1.0, _dim()),
    "dimensionless": UnitDef("dimensionless", 1.0, _dim()),
    "%": UnitDef("%", 0.01, _dim()),
    "m": UnitDef("m", 1.0, _dim(L=1)),
    "cm": UnitDef("cm", 1e-2, _dim(L=1)),
    "mm": UnitDef("mm", 1e-3, _dim(L=1)),
    "um": UnitDef("um", 1e-6, _dim(L=1)),
    "nm": UnitDef("nm", 1e-9, _dim(L=1)),
    "km": UnitDef("km", 1e3, _dim(L=1)),
    "kg": UnitDef("kg", 1.0, _dim(M=1)),
    "g": UnitDef("g", 1e-3, _dim(M=1)),
    "mg": UnitDef("mg", 1e-6, _dim(M=1)),
    "s": UnitDef("s", 1.0, _dim(T=1)),
    "ms": UnitDef("ms", 1e-3, _dim(T=1)),
    "min": UnitDef("min", 60.0, _dim(T=1)),
    "h": UnitDef("h", 3600.0, _dim(T=1)),
    "K": UnitDef("K", 1.0, _dim(Theta=1), 0.0),
    "C": UnitDef("C", 1.0, _dim(Theta=1), 273.15),
    "degC": UnitDef("degC", 1.0, _dim(Theta=1), 273.15),
    "°C": UnitDef("°C", 1.0, _dim(Theta=1), 273.15),
    "F": UnitDef("F", 5.0 / 9.0, _dim(Theta=1), 273.15 - 32.0 * 5.0 / 9.0),
    "L": UnitDef("L", 1e-3, _dim(L=3)),
    "mL": UnitDef("mL", 1e-6, _dim(L=3)),
    "A": UnitDef("A", 1.0, _dim(I=1)),
    "ohm": UnitDef("ohm", 1.0, _dim(L=2, M=1, T=-3, I=-2)),
    "mol": UnitDef("mol", 1.0, _dim(N=1)),
    "cd": UnitDef("cd", 1.0, _dim(J=1)),
    "Hz": UnitDef("Hz", 1.0, _dim(T=-1)),
    "1/s": UnitDef("1/s", 1.0, _dim(T=-1)),
    "m/s": UnitDef("m/s", 1.0, _dim(L=1, T=-1)),
    "m/s^2": UnitDef("m/s^2", 1.0, _dim(L=1, T=-2)),
    "N": UnitDef("N", 1.0, _dim(L=1, M=1, T=-2)),
    "Pa": UnitDef("Pa", 1.0, _dim(L=-1, M=1, T=-2)),
    "J": UnitDef("J", 1.0, _dim(L=2, M=1, T=-2)),
    "kJ": UnitDef("kJ", 1e3, _dim(L=2, M=1, T=-2)),
    "eV": UnitDef("eV", 1.602176634e-19, _dim(L=2, M=1, T=-2)),
    "W": UnitDef("W", 1.0, _dim(L=2, M=1, T=-3)),
    "V": UnitDef("V", 1.0, _dim(L=2, M=1, T=-3, I=-1)),
    "kg/m^3": UnitDef("kg/m^3", 1.0, _dim(L=-3, M=1)),
    "g/cm^3": UnitDef("g/cm^3", 1e3, _dim(L=-3, M=1)),
    "S/m": UnitDef("S/m", 1.0, _dim(L=-3, M=-1, T=3, I=2)),
    "S/cm": UnitDef("S/cm", 100.0, _dim(L=-3, M=-1, T=3, I=2)),
    "mS/cm": UnitDef("mS/cm", 0.1, _dim(L=-3, M=-1, T=3, I=2)),
}


def _same_dim(a: DimensionVector, b: DimensionVector) -> bool:
    return (
        abs(a.length - b.length) < 1e-6
        and abs(a.mass - b.mass) < 1e-6
        and abs(a.time - b.time) < 1e-6
        and abs(a.temperature - b.temperature) < 1e-6
        and abs(a.current - b.current) < 1e-6
        and abs(a.amount - b.amount) < 1e-6
        and abs(a.luminous_intensity - b.luminous_intensity) < 1e-6
    )


def _combine_dim(a: DimensionVector, b: DimensionVector, sign: float) -> DimensionVector:
    return DimensionVector(
        length=a.length + sign * b.length,
        mass=a.mass + sign * b.mass,
        time=a.time + sign * b.time,
        temperature=a.temperature + sign * b.temperature,
        current=a.current + sign * b.current,
        amount=a.amount + sign * b.amount,
        luminous_intensity=a.luminous_intensity + sign * b.luminous_intensity,
    )


def _scale_dim(a: DimensionVector, factor: float) -> DimensionVector:
    return DimensionVector(
        length=a.length * factor,
        mass=a.mass * factor,
        time=a.time * factor,
        temperature=a.temperature * factor,
        current=a.current * factor,
        amount=a.amount * factor,
        luminous_intensity=a.luminous_intensity * factor,
    )


class DimensionalAnalysisEngine:
    """SI unit conversion and AST-based dimensional consistency checker."""

    def get_unit(self, unit_str: str) -> UnitDef:
        cleaned = unit_str.strip()
        if cleaned not in UNIT_REGISTRY:
            raise InvalidUnitError(f"Unsupported or unknown unit '{unit_str}'.")
        return UNIT_REGISTRY[cleaned]

    def convert(self, value: float, from_unit: str, to_unit: str) -> UnitConversionResult:
        u_from = self.get_unit(from_unit)
        u_to = self.get_unit(to_unit)
        if not _same_dim(u_from.dimension, u_to.dimension):
            raise DimensionalMismatchError(
                f"Cannot convert incompatible units '{from_unit}' and '{to_unit}'."
            )
        si_val = value * u_from.scale_to_si + u_from.offset_to_si
        target_val = (si_val - u_to.offset_to_si) / u_to.scale_to_si
        note = (
            "Affine temperature offset applied."
            if u_from.offset_to_si != 0.0 or u_to.offset_to_si != 0.0
            else None
        )
        return UnitConversionResult(
            original_value=value,
            original_unit=from_unit,
            target_unit=to_unit,
            converted_value=round(target_val, 10),
            dimension=u_from.dimension,
            notes=note,
        )

    def infer_expression_dimension(
        self, expr_str: str, variable_units: dict[str, str]
    ) -> DimensionVector:
        validate_safe_ast(expr_str)
        tree = ast.parse(expr_str.strip().replace("^", "**"), mode="eval")

        def _walk(node: ast.AST) -> DimensionVector:
            if isinstance(node, ast.Expression):
                return _walk(node.body)
            if isinstance(node, ast.Constant):
                return _dim()
            if isinstance(node, ast.Name):
                if node.id in ("pi", "e"):
                    return _dim()
                if node.id not in variable_units:
                    raise InvalidUnitError(f"Missing unit for symbol '{node.id}'.")
                return self.get_unit(variable_units[node.id]).dimension
            if isinstance(node, ast.UnaryOp):
                return _walk(node.operand)
            if isinstance(node, ast.BinOp):
                left = _walk(node.left)
                right = _walk(node.right)
                if isinstance(node.op, (ast.Add, ast.Sub)):
                    if not _same_dim(left, right):
                        raise DimensionalMismatchError(
                            f"Cannot add/subtract incompatible dimensions: {left} vs {right}"
                        )
                    return left
                if isinstance(node.op, ast.Mult):
                    return _combine_dim(left, right, 1.0)
                if isinstance(node.op, ast.Div):
                    return _combine_dim(left, right, -1.0)
                if isinstance(node.op, ast.Pow):
                    if not right.is_dimensionless():
                        raise DimensionalMismatchError("Exponent must be dimensionless.")
                    if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (int, float)):
                        return _scale_dim(left, float(node.right.value))
                    if (
                        isinstance(node.right, ast.UnaryOp)
                        and isinstance(node.right.op, ast.USub)
                        and isinstance(node.right.operand, ast.Constant)
                        and isinstance(node.right.operand.value, (int, float))
                    ):
                        return _scale_dim(left, -float(node.right.operand.value))
                    if left.is_dimensionless():
                        return _dim()
                    raise DimensionalMismatchError("Non-constant exponent on dimensional quantity.")
            if isinstance(node, ast.Call):
                arg_dim = _walk(node.args[0])
                func_name = node.func.id if isinstance(node.func, ast.Name) else ""
                if func_name == "sqrt":
                    return _scale_dim(arg_dim, 0.5)
                if func_name == "abs" or func_name == "Abs":
                    return arg_dim
                if not arg_dim.is_dimensionless():
                    raise DimensionalMismatchError(
                        f"Transcendental function '{func_name}' requires a dimensionless argument."
                    )
                return _dim()
            raise DimensionalMismatchError("Unsupported expression node for dimensional analysis.")

        return _walk(tree)

    def check_equation_consistency(
        self, expr_str: str, variable_units: dict[str, str]
    ) -> UnitCheckResult:
        if "=" not in expr_str:
            try:
                dim = self.infer_expression_dimension(expr_str, variable_units)
                return UnitCheckResult(
                    consistent=True,
                    status="CONSISTENT",
                    lhs_dimension=dim,
                    explanation="Expression is dimensionally self-consistent.",
                )
            except InvalidUnitError as exc:
                return UnitCheckResult(
                    consistent=None,
                    status="MISSING_UNITS",
                    explanation=str(exc),
                    warnings=["Supply units for all symbols to verify dimensional consistency."],
                )
            except DimensionalMismatchError as exc:
                return UnitCheckResult(
                    consistent=False,
                    status="INCONSISTENT",
                    explanation=str(exc),
                )

        parts = expr_str.split("=")
        if len(parts) != 2:
            return UnitCheckResult(
                consistent=False,
                status="UNSUPPORTED",
                explanation="Equation must have exactly one '=' sign.",
            )
        try:
            lhs_dim = self.infer_expression_dimension(parts[0], variable_units)
            rhs_dim = self.infer_expression_dimension(parts[1], variable_units)
        except InvalidUnitError as exc:
            return UnitCheckResult(
                consistent=None,
                status="MISSING_UNITS",
                explanation=str(exc),
                warnings=["Supply units for all symbols to verify dimensional consistency."],
            )
        except DimensionalMismatchError as exc:
            return UnitCheckResult(
                consistent=False,
                status="INCONSISTENT",
                explanation=str(exc),
            )

        if _same_dim(lhs_dim, rhs_dim):
            return UnitCheckResult(
                consistent=True,
                status="CONSISTENT",
                lhs_dimension=lhs_dim,
                rhs_dimension=rhs_dim,
                explanation="LHS and RHS dimensions match.",
            )
        return UnitCheckResult(
            consistent=False,
            status="INCONSISTENT",
            lhs_dimension=lhs_dim,
            rhs_dimension=rhs_dim,
            explanation=f"LHS dimension {lhs_dim} does not match RHS dimension {rhs_dim}.",
        )
