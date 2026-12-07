from __future__ import annotations

import math

import pytest

from app.scientific_reasoning.engines import (
    ConstraintEngine,
    DimensionalAnalysisEngine,
    NumericalEngine,
    SensitivityEngine,
    StatisticalEngine,
    SymbolicEngine,
    UncertaintyEngine,
)
from app.scientific_reasoning.exceptions import (
    DivisionByZeroDomainError,
    InsufficientDatasetError,
    InvalidMathExpressionError,
    UnsupportedMathOperationError,
)
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.variable import ScientificVariable


def test_symbolic_engine_operations_and_safety() -> None:
    engine = SymbolicEngine()

    simp, _ = engine.simplify("(x**2 - 1)/(x - 1)")
    assert simp == "x + 1"

    exp, _ = engine.expand("(x + 2)**2")
    assert exp == "x**2 + 4*x + 4"

    fac, _ = engine.factor("x**2 - 9")
    assert fac == "(x - 3)*(x + 3)"

    diff_res, _ = engine.differentiate("x**3 + 2*x", "x")
    assert diff_res == "3*x**2 + 2"

    int_res, _ = engine.integrate("3*x**2", "x")
    assert int_res == "x**3"

    solved, _ = engine.solve_equation("2*x + 6 = 0", "x")
    assert solved == ["-3"]

    lin = engine.solve_linear_system([[1.0, 1.0], [1.0, -1.0]], [5.0, 1.0])
    assert lin["solution"] == [3.0, 2.0]

    for unsafe in [
        "__import__('os').system('echo pwned')",
        "open('/etc/passwd')",
        "lambda x: x + 1",
    ]:
        with pytest.raises((InvalidMathExpressionError, UnsupportedMathOperationError)):
            engine.simplify(unsafe)


def test_numerical_engine_evaluate_root_and_integrate() -> None:
    engine = NumericalEngine()

    eval_res = engine.evaluate("2*x + y", {"x": 3.0, "y": 4.0})
    assert math.isclose(eval_res, 10.0, rel_tol=1e-9)

    with pytest.raises(DivisionByZeroDomainError):
        engine.evaluate("1 / x", {"x": 0.0})

    root_res = engine.find_root("x**2 - 4", target="x", bounds=(0.0, 5.0), tolerance=1e-9)
    assert root_res["converged"] is True
    assert math.isclose(root_res["root"], 2.0, abs_tol=1e-7)

    int_res = engine.integrate_numerical("x**2", wrt="x", bounds=(0.0, 3.0))
    assert math.isclose(int_res["integral"], 9.0, abs_tol=1e-6)


def test_dimensional_analysis_engine() -> None:
    engine = DimensionalAnalysisEngine()

    assert math.isclose(engine.convert(25.0, "degC", "K").converted_value, 298.15, abs_tol=1e-6)
    assert math.isclose(engine.convert(1000.0, "mL", "L").converted_value, 1.0, abs_tol=1e-9)

    consistent = engine.check_equation_consistency(
        "F = m * a",
        {"F": "N", "m": "kg", "a": "m/s^2"},
    )
    assert consistent.status == "CONSISTENT"

    inconsistent = engine.check_equation_consistency(
        "F = m + a",
        {"F": "N", "m": "kg", "a": "m/s^2"},
    )
    assert inconsistent.status == "INCONSISTENT"

    exp_ok = engine.check_equation_consistency(
        "y = A * exp(-k * t)",
        {"y": "mol", "A": "mol", "k": "1/s", "t": "s"},
    )
    assert exp_ok.status == "CONSISTENT"

    exp_bad = engine.check_equation_consistency(
        "y = exp(t)",
        {"y": "1", "t": "s"},
    )
    assert exp_bad.status == "INCONSISTENT"


def test_statistical_engine() -> None:
    engine = StatisticalEngine()

    desc = engine.analyze(method="descriptive", x=[1.0, 2.0, 3.0, 4.0, 5.0])
    assert math.isclose(desc.summary_stats["mean"], 3.0)
    assert math.isclose(desc.summary_stats["median"], 3.0)

    reg = engine.analyze(method="linear_regression", x=[1.0, 2.0, 3.0, 4.0], y=[2.0, 4.0, 6.0, 8.0])
    assert math.isclose(reg.summary_stats["slope"], 2.0, abs_tol=1e-9)
    assert math.isclose(reg.summary_stats["r_squared"], 1.0, abs_tol=1e-9)

    ttest = engine.analyze(method="ttest_ind", x=[10.0, 11.0, 12.0, 10.5], y=[2.0, 2.5, 3.0, 2.2])
    assert ttest.p_value is not None and ttest.p_value < 0.01

    with pytest.raises(InsufficientDatasetError):
        engine.analyze(method="pearson", x=[1.0], y=[2.0])


def test_uncertainty_sensitivity_and_constraints() -> None:
    unc_engine = UncertaintyEngine()
    # V = I * R at I=2.0 +/- 0.1, R=5.0 +/- 0.2 -> V=10, sigma=sqrt((5*0.1)^2 + (2*0.2)^2)=sqrt(0.25+0.16)=sqrt(0.41)
    unc_res = unc_engine.propagate("I * R", {"I": 2.0, "R": 5.0}, {"I": 0.1, "R": 0.2})
    assert math.isclose(unc_res.value, 10.0)
    assert unc_res.standard_uncertainty is not None
    assert math.isclose(unc_res.standard_uncertainty, math.sqrt(0.41), rel_tol=1e-6)

    no_unc = unc_engine.propagate("I * R", {"I": 2.0, "R": 5.0}, {})
    assert no_unc.standard_uncertainty is None
    assert set(no_unc.missing_uncertainties) == {"I", "R"}

    sens_engine = SensitivityEngine()
    sens_res = sens_engine.analyze("I**2 * R", {"I": 3.0, "R": 4.0})
    assert math.isclose(sens_res.baseline_output, 36.0)
    assert sens_res.dominant_parameter == "I"

    constraint_engine = ConstraintEngine()
    checks = constraint_engine.evaluate_constraints(
        variables=[
            ScientificVariable(symbol="T", name="Temperature", unit="K", value=-5.0),
        ],
        equations=[
            ScientificEquation(
                name="IdealGas",
                expression="P = n * R * T / V",
                applicability_conditions=["Dilute gas regime"],
            )
        ],
        dimensional_checks=[],
        evaluated_outputs={"P": 100.0},
    )
    statuses = {c.constraint_name: c.status for c in checks}
    assert statuses["finite_real_outputs"] == "PASS"
    assert statuses["physical_non_negative_T"] == "FAIL"
    assert statuses["equation_applicability_conditions"] == "UNKNOWN"
