from __future__ import annotations

import uuid

from app.scientific_simulation.exceptions import MissingSimulationParametersError
from app.scientific_simulation.schemas.model import SimulationModelSpec, SolverConfig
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


class AlgebraicSolver:
    """Evaluates algebraic and parameterized models sequentially with domain/bound checks."""

    def solve(
        self,
        model: SimulationModelSpec,
        parameters: dict[str, float],
        solver_config: SolverConfig,
        scenario_label: str = "baseline",
    ) -> SimulationRunRecord:
        compiled = compile_safe_equations(model.equations)
        env = dict(parameters)
        outputs: dict[str, float] = {}

        for target, expr in compiled:
            required = {str(s) for s in expr.free_symbols}
            missing = sorted(required - set(env.keys()))
            if missing:
                raise MissingSimulationParametersError(
                    f"Missing parameters for '{target}': {', '.join(missing)}"
                )
            val = eval_safe_expr(expr, env)
            env[target] = val
            outputs[target] = val

        validate_boundary_conditions(outputs, model.boundary_conditions)

        unit_map = {eq.target: eq.unit for eq in model.equations if eq.unit}
        summaries = [
            VariableSummaryStats(
                variable=k,
                unit=unit_map.get(k),
                min_value=v,
                max_value=v,
                mean_value=v,
                std_dev=0.0,
                final_value=v,
            )
            for k, v in outputs.items()
        ]

        return SimulationRunRecord(
            run_id=f"run_{uuid.uuid4().hex[:10]}",
            scenario_label=scenario_label,
            parameters=parameters,
            status=SimulationStatus.COMPLETED,
            scalar_outputs=outputs,
            summaries=summaries,
            diagnostics=NumericalDiagnostics(
                method="direct_algebraic",
                converged=True,
                steps_executed=len(compiled),
                stability_notes=["Exact algebraic substitution within floating-point precision."],
            ),
        )
