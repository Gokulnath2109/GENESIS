from __future__ import annotations

import math

import pytest

from app.scientific_simulation.exceptions import (
    InvalidBoundaryConditionsError,
    InvalidSimulationDomainError,
    InvalidSimulationEquationError,
    MissingInitialConditionsError,
    NumericalInstabilityError,
    ResourceLimitExceededError,
)
from app.scientific_simulation.schemas.model import (
    BoundaryCondition,
    InitialCondition,
    ModelCategory,
    ModelEquationSpec,
    SimulationModelSpec,
    SimulationParameter,
    SolverConfig,
)
from app.scientific_simulation.schemas.simulation_request import (
    DistributionSpec,
    ParameterSweepAxis,
)
from app.scientific_simulation.schemas.simulation_result import SimulationStatus
from app.scientific_simulation.services.parameter_sweep_service import (
    ParameterSweepService,
)
from app.scientific_simulation.solvers import (
    AlgebraicSolver,
    DiscreteSolver,
    ODESolver,
    StochasticSolver,
)


def test_algebraic_solver_and_security() -> None:
    solver = AlgebraicSolver()
    model = SimulationModelSpec(
        name="OhmsLawPower",
        category=ModelCategory.ALGEBRAIC_MODEL,
        equations=[
            ModelEquationSpec(target="V", expression="I * R", unit="V"),
            ModelEquationSpec(target="P", expression="V * I", unit="W"),
        ],
    )
    run = solver.solve(model, {"I": 2.0, "R": 5.0}, SolverConfig(method="direct_algebraic"))
    assert run.status == SimulationStatus.COMPLETED
    assert math.isclose(run.scalar_outputs["V"], 10.0)
    assert math.isclose(run.scalar_outputs["P"], 20.0)

    div_zero = SimulationModelSpec(
        name="DivZero",
        category=ModelCategory.ALGEBRAIC_MODEL,
        equations=[ModelEquationSpec(target="y", expression="1 / x")],
    )
    with pytest.raises(InvalidSimulationDomainError):
        solver.solve(div_zero, {"x": 0.0}, SolverConfig(method="direct_algebraic"))

    unsafe = SimulationModelSpec(
        name="Unsafe",
        category=ModelCategory.ALGEBRAIC_MODEL,
        equations=[ModelEquationSpec(target="y", expression="__import__('os').system('ls')")],
    )
    with pytest.raises(InvalidSimulationEquationError):
        solver.solve(unsafe, {}, SolverConfig(method="direct_algebraic"))


def test_ode_solver_analytical_reference_and_guards() -> None:
    solver = ODESolver()
    # dy/dt = -k * y, y(0) = 10, k = 0.5, t in [0, 2] -> exact y(2) = 10 * exp(-1)
    model = SimulationModelSpec(
        name="ExponentialDecay",
        category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
        state_variables=["y"],
        equations=[ModelEquationSpec(target="y", expression="-k * y")],
    )
    ics = [InitialCondition(state_variable="y", initial_value=10.0)]
    exact = 10.0 * math.exp(-1.0)

    rk4_run = solver.solve(
        model,
        {"k": 0.5},
        ics,
        SolverConfig(method="rk4", t_start=0.0, t_end=2.0, dt=0.05),
    )
    euler_run = solver.solve(
        model,
        {"k": 0.5},
        ics,
        SolverConfig(method="euler", t_start=0.0, t_end=2.0, dt=0.05),
    )
    rk4_err = abs(rk4_run.scalar_outputs["y"] - exact)
    euler_err = abs(euler_run.scalar_outputs["y"] - exact)
    assert rk4_err < 1e-6
    assert rk4_err < euler_err

    with pytest.raises(MissingInitialConditionsError):
        solver.solve(model, {"k": 0.5}, [], SolverConfig(method="rk4", t_start=0.0, t_end=2.0, dt=0.1))

    with pytest.raises(ResourceLimitExceededError):
        solver.solve(
            model,
            {"k": 0.5},
            ics,
            SolverConfig(method="rk4", t_start=0.0, t_end=100.0, dt=0.001, max_iterations=5000),
        )

    # Overflow detection: dy/dt = 100 * y
    blowup = SimulationModelSpec(
        name="Blowup",
        category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
        state_variables=["y"],
        equations=[ModelEquationSpec(target="y", expression="100 * y")],
    )
    with pytest.raises(NumericalInstabilityError):
        solver.solve(blowup, {}, ics, SolverConfig(method="euler", t_start=0.0, t_end=5.0, dt=0.1))

    pde_bc = model.model_copy(
        update={"boundary_conditions": [BoundaryCondition(variable="y", condition_type="dirichlet_unsupported")]}
    )
    with pytest.raises(InvalidBoundaryConditionsError):
        solver.solve(pde_bc, {"k": 0.5}, ics, SolverConfig(method="rk4", t_start=0.0, t_end=1.0, dt=0.1))


def test_discrete_stochastic_and_parameter_sweep() -> None:
    disc = DiscreteSolver()
    disc_model = SimulationModelSpec(
        name="GeometricGrowth",
        category=ModelCategory.DISCRETE_TIME_MODEL,
        state_variables=["x"],
        equations=[ModelEquationSpec(target="x", expression="r * x")],
    )
    disc_run = disc.solve(
        disc_model,
        {"r": 2.0},
        [InitialCondition(state_variable="x", initial_value=1.0)],
        SolverConfig(method="discrete_step", num_steps=4),
    )
    assert math.isclose(disc_run.scalar_outputs["x"], 16.0)

    stoch = StochasticSolver()
    alg_model = SimulationModelSpec(
        name="Area",
        category=ModelCategory.ALGEBRAIC_MODEL,
        equations=[ModelEquationSpec(target="A", expression="w * h")],
        parameters=[SimulationParameter(symbol="h", name="Height", value=2.0)],
    )
    dists = [DistributionSpec(symbol="w", distribution="uniform", params={"low": 1.0, "high": 3.0})]
    mc1 = stoch.solve(
        alg_model,
        {"h": 2.0},
        [],
        SolverConfig(method="monte_carlo", monte_carlo_samples=50, random_seed=99),
        dists,
    )
    mc2 = stoch.solve(
        alg_model,
        {"h": 2.0},
        [],
        SolverConfig(method="monte_carlo", monte_carlo_samples=50, random_seed=99),
        dists,
    )
    assert math.isclose(mc1.scalar_outputs["A"], mc2.scalar_outputs["A"])
    assert "p50" in mc1.summaries[0].quantiles

    sweep = ParameterSweepService()
    grid = sweep.expand_axes(
        [
            ParameterSweepAxis(symbol="a", scale="linear", start=1.0, stop=3.0, num_points=3),
            ParameterSweepAxis(symbol="b", scale="log", start=1.0, stop=100.0, num_points=3),
        ],
        base_parameters={"c": 10.0},
    )
    assert len(grid) == 9

    with pytest.raises(ResourceLimitExceededError):
        sweep.expand_axes(
            [ParameterSweepAxis(symbol="a", scale="linear", start=1.0, stop=10.0, num_points=200)],
            base_parameters={},
        )
