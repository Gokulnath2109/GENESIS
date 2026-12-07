from __future__ import annotations

import math
import statistics
import uuid

import sympy as sp

from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    InvalidSimulationRequestError,
    MissingInitialConditionsError,
    MissingSimulationParametersError,
    ResourceLimitExceededError,
    UnsupportedSolverError,
)
from app.scientific_simulation.schemas.model import (
    InitialCondition,
    SimulationModelSpec,
    SolverConfig,
)
from app.scientific_simulation.schemas.simulation_result import (
    NumericalDiagnostics,
    SimulationRunRecord,
    SimulationStatus,
    VariableSummaryStats,
)
from app.scientific_simulation.solvers.base import (
    compile_safe_equations,
    eval_safe_expr,
    validate_boundary_conditions,
)


class ODESolver:
    """Explicit Euler and 4th-order Runge-Kutta (RK4) solver for coupled ODE initial-value problems."""

    def solve(
        self,
        model: SimulationModelSpec,
        parameters: dict[str, float],
        initial_conditions: list[InitialCondition],
        solver_config: SolverConfig,
        scenario_label: str = "baseline",
    ) -> SimulationRunRecord:
        if solver_config.method not in ("euler", "rk4"):
            raise UnsupportedSolverError(
                f"ODE solver supports 'euler' or 'rk4', got '{solver_config.method}'."
            )

        cfg = get_simulation_config()
        state_vars = model.state_variables or [eq.target for eq in model.equations]
        if len(state_vars) > cfg.max_state_variables:
            raise ResourceLimitExceededError(
                f"State variable count ({len(state_vars)}) exceeds limit of {cfg.max_state_variables}."
            )

        ic_map = {ic.state_variable: ic.initial_value for ic in initial_conditions}
        missing_ics = [sv for sv in state_vars if sv not in ic_map]
        if missing_ics:
            raise MissingInitialConditionsError(
                f"Missing initial conditions for state variable(s): {', '.join(missing_ics)}"
            )

        if solver_config.t_end <= solver_config.t_start:
            raise InvalidSimulationRequestError("t_end must be strictly greater than t_start.")

        dt = solver_config.dt
        total_steps = math.ceil((solver_config.t_end - solver_config.t_start) / dt)
        if total_steps > min(cfg.max_steps, solver_config.max_iterations):
            raise ResourceLimitExceededError(
                f"Requested ODE steps ({total_steps}) exceed maximum allowed ({min(cfg.max_steps, solver_config.max_iterations)})."
            )

        compiled = compile_safe_equations(model.equations)
        indep = model.independent_variable or "t"
        known_symbols = set(parameters.keys()) | set(state_vars) | {indep}
        for target, expr in compiled:
            missing_params = sorted({str(s) for s in expr.free_symbols} - known_symbols)
            if missing_params:
                raise MissingSimulationParametersError(
                    f"Missing parameters for ODE '{target}': {', '.join(missing_params)}"
                )

        coords, series = self._integrate(
            compiled=compiled,
            indep=indep,
            parameters=parameters,
            state_vars=state_vars,
            ic_map=ic_map,
            t_start=solver_config.t_start,
            dt=dt,
            total_steps=total_steps,
            method=solver_config.method,
            boundary_conditions=model.boundary_conditions,
        )

        # Downsample if exceeding max_output_points while always preserving final state
        stride = max(1, solver_config.sample_stride)
        if len(coords) // stride > cfg.max_output_points:
            stride = max(stride, math.ceil(len(coords) / cfg.max_output_points))

        sampled_coords = coords[::stride]
        if sampled_coords[-1] != coords[-1]:
            sampled_coords.append(coords[-1])

        sampled_series: dict[str, list[float]] = {}
        for sv in state_vars:
            vals = series[sv][::stride]
            if len(vals) < len(sampled_coords):
                vals.append(series[sv][-1])
            sampled_series[sv] = vals

        unit_map = {eq.target: eq.unit for eq in model.equations if eq.unit}
        summaries: list[VariableSummaryStats] = []
        final_outputs: dict[str, float] = {}
        for sv in state_vars:
            full_vals = series[sv]
            max_v = max(full_vals)
            peak_idx = full_vals.index(max_v)
            final_outputs[sv] = full_vals[-1]
            summaries.append(
                VariableSummaryStats(
                    variable=sv,
                    unit=unit_map.get(sv),
                    min_value=min(full_vals),
                    max_value=max_v,
                    mean_value=statistics.fmean(full_vals),
                    std_dev=statistics.pstdev(full_vals) if len(full_vals) > 1 else 0.0,
                    final_value=full_vals[-1],
                    peak_time=coords[peak_idx],
                )
            )

        return SimulationRunRecord(
            run_id=f"run_{uuid.uuid4().hex[:10]}",
            scenario_label=scenario_label,
            parameters=parameters,
            status=SimulationStatus.COMPLETED,
            coordinates=sampled_coords,
            series=sampled_series,
            scalar_outputs=final_outputs,
            summaries=summaries,
            diagnostics=NumericalDiagnostics(
                method=solver_config.method,
                converged=True,
                steps_executed=total_steps,
                step_size=dt,
                stability_notes=[
                    f"Fixed-step {solver_config.method.upper()} integration over [{solver_config.t_start}, {solver_config.t_end}] with dt={dt}."
                ],
            ),
        )

    @staticmethod
    def _integrate(
        *,
        compiled: list[tuple[str, sp.Expr]],
        indep: str,
        parameters: dict[str, float],
        state_vars: list[str],
        ic_map: dict[str, float],
        t_start: float,
        dt: float,
        total_steps: int,
        method: str,
        boundary_conditions: list,
    ) -> tuple[list[float], dict[str, list[float]]]:
        t = float(t_start)
        state = {sv: float(ic_map[sv]) for sv in state_vars}
        validate_boundary_conditions(state, boundary_conditions)

        coords = [t]
        series: dict[str, list[float]] = {sv: [state[sv]] for sv in state_vars}

        def rhs(t_val: float, y: dict[str, float]) -> dict[str, float]:
            env = {**parameters, **y, indep: t_val}
            return {target: eval_safe_expr(expr, env) for target, expr in compiled}

        for _ in range(total_steps):
            if method == "euler":
                k1 = rhs(t, state)
                next_state = {sv: state[sv] + dt * k1[sv] for sv in state_vars}
            else:
                k1 = rhs(t, state)
                y2 = {sv: state[sv] + 0.5 * dt * k1[sv] for sv in state_vars}
                k2 = rhs(t + 0.5 * dt, y2)
                y3 = {sv: state[sv] + 0.5 * dt * k2[sv] for sv in state_vars}
                k3 = rhs(t + 0.5 * dt, y3)
                y4 = {sv: state[sv] + dt * k3[sv] for sv in state_vars}
                k4 = rhs(t + dt, y4)
                next_state = {
                    sv: state[sv] + (dt / 6.0) * (k1[sv] + 2.0 * k2[sv] + 2.0 * k3[sv] + k4[sv])
                    for sv in state_vars
                }

            validate_boundary_conditions(next_state, boundary_conditions)
            t += dt
            state = next_state
            coords.append(t)
            for sv in state_vars:
                series[sv].append(state[sv])

        return coords, series
