from __future__ import annotations

import statistics
import uuid

from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    MissingInitialConditionsError,
    MissingSimulationParametersError,
    ResourceLimitExceededError,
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


class DiscreteSolver:
    """Deterministic recurrence and difference-equation solver."""

    def solve(
        self,
        model: SimulationModelSpec,
        parameters: dict[str, float],
        initial_conditions: list[InitialCondition],
        solver_config: SolverConfig,
        scenario_label: str = "baseline",
    ) -> SimulationRunRecord:
        cfg = get_simulation_config()
        state_vars = model.state_variables or [eq.target for eq in model.equations]
        ic_map = {ic.state_variable: ic.initial_value for ic in initial_conditions}
        missing_ics = [sv for sv in state_vars if sv not in ic_map]
        if missing_ics:
            raise MissingInitialConditionsError(
                f"Missing initial conditions for discrete state(s): {', '.join(missing_ics)}"
            )

        steps = solver_config.num_steps or int(solver_config.t_end - solver_config.t_start)
        if steps < 1:
            steps = 10
        if steps > min(cfg.max_steps, solver_config.max_iterations):
            raise ResourceLimitExceededError(
                f"Discrete step count ({steps}) exceeds limit of {min(cfg.max_steps, solver_config.max_iterations)}."
            )

        compiled = compile_safe_equations(model.equations)
        indep = model.independent_variable or "k"
        known = set(parameters.keys()) | set(state_vars) | {indep}
        for target, expr in compiled:
            missing_p = sorted({str(s) for s in expr.free_symbols} - known)
            if missing_p:
                raise MissingSimulationParametersError(
                    f"Missing parameters for discrete equation '{target}': {', '.join(missing_p)}"
                )

        state = {sv: float(ic_map[sv]) for sv in state_vars}
        validate_boundary_conditions(state, model.boundary_conditions)

        coords: list[float] = [0.0]
        series: dict[str, list[float]] = {sv: [state[sv]] for sv in state_vars}

        for step_idx in range(steps):
            env = {**parameters, **state, indep: float(step_idx)}
            next_state = {target: eval_safe_expr(expr, env) for target, expr in compiled}
            validate_boundary_conditions(next_state, model.boundary_conditions)
            state = next_state
            coords.append(float(step_idx + 1))
            for sv in state_vars:
                series[sv].append(state[sv])

        unit_map = {eq.target: eq.unit for eq in model.equations if eq.unit}
        summaries = [
            VariableSummaryStats(
                variable=sv,
                unit=unit_map.get(sv),
                min_value=min(series[sv]),
                max_value=max(series[sv]),
                mean_value=statistics.fmean(series[sv]),
                std_dev=statistics.pstdev(series[sv]) if len(series[sv]) > 1 else 0.0,
                final_value=series[sv][-1],
            )
            for sv in state_vars
        ]

        return SimulationRunRecord(
            run_id=f"run_{uuid.uuid4().hex[:10]}",
            scenario_label=scenario_label,
            parameters=parameters,
            status=SimulationStatus.COMPLETED,
            coordinates=coords,
            series=series,
            scalar_outputs={sv: series[sv][-1] for sv in state_vars},
            summaries=summaries,
            diagnostics=NumericalDiagnostics(
                method="discrete_step",
                converged=True,
                steps_executed=steps,
                step_size=1.0,
                stability_notes=[f"Executed {steps} discrete recurrence iterations."],
            ),
        )
