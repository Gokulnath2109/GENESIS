from __future__ import annotations

import math

from app.scientific_reasoning.engines.dimensional_analysis_engine import (
    DimensionalAnalysisEngine,
)
from app.scientific_reasoning.exceptions import InvalidUnitError
from app.scientific_simulation.exceptions import SimulationDimensionalMismatchError
from app.scientific_simulation.schemas.model import (
    InitialCondition,
    ModelCategory,
    SimulationModelSpec,
    SolverConfig,
)
from app.scientific_simulation.schemas.simulation_result import (
    SimulationRunRecord,
    SimulationStatus,
    ValidationReport,
    ValidationStatus,
)
from app.scientific_simulation.solvers.ode_solver import ODESolver


class NumericalVerificationService:
    """Separates unit/model checks, numerical convergence checks, and experimental comparison."""

    def __init__(self) -> None:
        self.dim_engine = DimensionalAnalysisEngine()

    def check_dimensions(self, model: SimulationModelSpec) -> list[str]:
        unit_map: dict[str, str] = {p.symbol: p.unit for p in model.parameters if p.unit}
        for eq in model.equations:
            if eq.unit:
                unit_map[eq.target] = eq.unit
        if not unit_map or model.category != ModelCategory.ALGEBRAIC_MODEL:
            return []

        notes: list[str] = []
        for eq in model.equations:
            if eq.target not in unit_map:
                continue
            try:
                res = self.dim_engine.check_equation_consistency(
                    f"{eq.target} = {eq.expression}",
                    unit_map,
                )
                if res.status == "INCONSISTENT":
                    raise SimulationDimensionalMismatchError(
                        f"Dimensional mismatch in '{eq.target}': {res.explanation}"
                    )
                notes.append(f"Dimensional check '{eq.target}': {res.status}")
            except InvalidUnitError as exc:
                notes.append(f"Dimensional check skipped for '{eq.target}': {exc}")
        return notes

    def verify_and_validate(
        self,
        *,
        model: SimulationModelSpec,
        runs: list[SimulationRunRecord],
        initial_conditions: list[InitialCondition],
        solver_config: SolverConfig,
        run_convergence_check: bool,
        experimental_observations: dict[str, list[float]] | None,
        dim_notes: list[str],
    ) -> ValidationReport:
        model_checks = list(dim_notes)
        numerical_checks: list[str] = []
        limitations = [
            "Numerical verification confirms solver behavior on this configuration; it does not prove physical validity."
        ]

        completed_runs = [r for r in runs if r.status == SimulationStatus.COMPLETED]
        if not completed_runs:
            return ValidationReport(
                validation_status=ValidationStatus.VALIDATION_FAILED,
                model_checks=model_checks,
                numerical_checks=["No completed simulation runs available to verify."],
                limitations=limitations,
            )

        primary = completed_runs[0]
        if primary.diagnostics.converged:
            numerical_checks.append(
                f"Primary run '{primary.run_id}' converged via {primary.diagnostics.method}."
            )

        # Step-size refinement convergence check for ODEs
        if (
            run_convergence_check
            and model.category == ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION
            and solver_config.method in ("euler", "rk4")
        ):
            half_cfg = solver_config.model_copy(update={"dt": solver_config.dt / 2.0})
            refined = ODESolver().solve(
                model,
                primary.parameters,
                initial_conditions,
                half_cfg,
                scenario_label="convergence_half_dt",
            )
            diffs = [
                abs(primary.scalar_outputs[k] - refined.scalar_outputs[k])
                for k in primary.scalar_outputs
                if k in refined.scalar_outputs
            ]
            max_diff = max(diffs) if diffs else 0.0
            primary.diagnostics.step_sensitivity_diff = max_diff
            numerical_checks.append(
                f"Step-halving check (dt={solver_config.dt} vs dt/2={half_cfg.dt}): max final-state diff = {max_diff:.6e}."
            )

        exp_comp: dict[str, object] | None = None
        if experimental_observations:
            rmse_map: dict[str, float] = {}
            for var, obs_vals in experimental_observations.items():
                if var in primary.series and obs_vals:
                    sim_vals = primary.series[var]
                    n = min(len(sim_vals), len(obs_vals))
                    if n > 0:
                        mse = sum((sim_vals[i] - obs_vals[i]) ** 2 for i in range(n)) / n
                        rmse_map[var] = math.sqrt(mse)
            exp_comp = {
                "compared_variables": sorted(rmse_map.keys()),
                "rmse": rmse_map,
                "note": "Comparison against user-supplied experimental observations.",
            }
            val_status = ValidationStatus.EXPERIMENTALLY_COMPARED
        elif numerical_checks:
            val_status = ValidationStatus.NUMERICALLY_VERIFIED
            limitations.append("No experimental observations supplied; experimental validation not performed.")
        else:
            val_status = ValidationStatus.PARTIALLY_VALIDATED

        return ValidationReport(
            validation_status=val_status,
            model_checks=model_checks,
            numerical_checks=numerical_checks,
            experimental_comparison=exp_comp,
            limitations=limitations,
        )
