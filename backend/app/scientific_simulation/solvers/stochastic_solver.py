from __future__ import annotations

import random
import statistics
import uuid

from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    InvalidSimulationRequestError,
    MissingSimulationParametersError,
    ResourceLimitExceededError,
)
from app.scientific_simulation.schemas.model import (
    InitialCondition,
    ModelCategory,
    SimulationModelSpec,
    SolverConfig,
)
from app.scientific_simulation.schemas.simulation_request import DistributionSpec
from app.scientific_simulation.schemas.simulation_result import (
    NumericalDiagnostics,
    SimulationRunRecord,
    SimulationStatus,
    VariableSummaryStats,
)
from app.scientific_simulation.solvers.algebraic_solver import AlgebraicSolver
from app.scientific_simulation.solvers.discrete_solver import DiscreteSolver
from app.scientific_simulation.solvers.ode_solver import ODESolver


class StochasticSolver:
    """Reproducible Monte Carlo parameter-sampling solver over algebraic, ODE, or discrete models."""

    def solve(
        self,
        model: SimulationModelSpec,
        base_parameters: dict[str, float],
        initial_conditions: list[InitialCondition],
        solver_config: SolverConfig,
        distributions: list[DistributionSpec],
        scenario_label: str = "monte_carlo",
    ) -> SimulationRunRecord:
        if not distributions:
            raise InvalidSimulationRequestError(
                "Monte Carlo stochastic simulation requires explicit parameter distributions."
            )

        cfg = get_simulation_config()
        n_samples = solver_config.monte_carlo_samples
        if n_samples > cfg.max_monte_carlo_samples:
            raise ResourceLimitExceededError(
                f"Monte Carlo sample count ({n_samples}) exceeds limit of {cfg.max_monte_carlo_samples}."
            )

        self._validate_distributions(distributions)
        seed = solver_config.random_seed if solver_config.random_seed is not None else 42
        rng = random.Random(seed)

        # Pick underlying deterministic solver
        sub_config = solver_config.model_copy(
            update={
                "method": (
                    "direct_algebraic"
                    if model.category in (ModelCategory.ALGEBRAIC_MODEL, ModelCategory.STOCHASTIC_MODEL, ModelCategory.PARAMETERIZED_MODEL)
                    else ("discrete_step" if model.category == ModelCategory.DISCRETE_TIME_MODEL else "rk4")
                )
            }
        )

        collected: dict[str, list[float]] = {}
        failed_samples = 0
        warnings: list[str] = []

        for _ in range(n_samples):
            sample_params = dict(base_parameters)
            for dist in distributions:
                sample_params[dist.symbol] = self._sample_one(rng, dist)

            try:
                if model.category == ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION:
                    run = ODESolver().solve(model, sample_params, initial_conditions, sub_config)
                elif model.category == ModelCategory.DISCRETE_TIME_MODEL:
                    run = DiscreteSolver().solve(model, sample_params, initial_conditions, sub_config)
                else:
                    run = AlgebraicSolver().solve(model, sample_params, sub_config)
                for k, v in run.scalar_outputs.items():
                    collected.setdefault(k, []).append(v)
            except MissingSimulationParametersError:
                raise
            except Exception as exc:
                failed_samples += 1
                if len(warnings) < 5:
                    warnings.append(f"Sample failed: {exc}")

        if not collected:
            return SimulationRunRecord(
                run_id=f"run_{uuid.uuid4().hex[:10]}",
                scenario_label=scenario_label,
                parameters=base_parameters,
                status=SimulationStatus.FAILED,
                diagnostics=NumericalDiagnostics(
                    method="monte_carlo",
                    converged=False,
                    steps_executed=n_samples,
                    stability_notes=["All Monte Carlo samples failed domain or numerical checks."],
                ),
                warnings=warnings,
                error_message="All Monte Carlo samples failed.",
            )

        if failed_samples > 0:
            warnings.append(f"{failed_samples} of {n_samples} Monte Carlo samples failed.")

        summaries: list[VariableSummaryStats] = []
        mean_outputs: dict[str, float] = {}
        for var_name, vals in collected.items():
            sorted_v = sorted(vals)
            n = len(sorted_v)
            q05 = sorted_v[max(0, int(0.05 * (n - 1)))]
            q50 = statistics.median(sorted_v)
            q95 = sorted_v[min(n - 1, int(0.95 * (n - 1)))]
            mean_v = statistics.fmean(sorted_v)
            mean_outputs[var_name] = mean_v
            summaries.append(
                VariableSummaryStats(
                    variable=var_name,
                    min_value=sorted_v[0],
                    max_value=sorted_v[-1],
                    mean_value=mean_v,
                    std_dev=statistics.stdev(sorted_v) if n > 1 else 0.0,
                    final_value=mean_v,
                    quantiles={"p05": q05, "p50": q50, "p95": q95},
                )
            )

        status = (
            SimulationStatus.PARTIALLY_COMPLETED
            if failed_samples > 0
            else SimulationStatus.COMPLETED
        )
        return SimulationRunRecord(
            run_id=f"run_{uuid.uuid4().hex[:10]}",
            scenario_label=scenario_label,
            parameters=base_parameters,
            status=status,
            coordinates=[float(i) for i in range(len(next(iter(collected.values()))))],
            series=collected,
            scalar_outputs=mean_outputs,
            summaries=summaries,
            diagnostics=NumericalDiagnostics(
                method="monte_carlo",
                converged=(failed_samples == 0),
                steps_executed=n_samples,
                stability_notes=[
                    f"Monte Carlo sampling (n={n_samples}, seed={seed}, failed={failed_samples}).",
                    "Distributions reflect user-specified parameter uncertainty assumptions.",
                ],
            ),
            warnings=warnings,
        )

    @staticmethod
    def _validate_distributions(distributions: list[DistributionSpec]) -> None:
        for d in distributions:
            if d.distribution == "uniform":
                if "low" not in d.params or "high" not in d.params or d.params["low"] >= d.params["high"]:
                    raise InvalidSimulationRequestError(
                        f"Uniform distribution for '{d.symbol}' requires low < high."
                    )
            elif d.distribution == "normal":
                if "mean" not in d.params or "std" not in d.params or d.params["std"] <= 0:
                    raise InvalidSimulationRequestError(
                        f"Normal distribution for '{d.symbol}' requires mean and std > 0."
                    )
            elif d.distribution == "triangular":
                if not {"low", "mode", "high"} <= set(d.params.keys()):
                    raise InvalidSimulationRequestError(
                        f"Triangular distribution for '{d.symbol}' requires low, mode, high."
                    )
                if not (d.params["low"] <= d.params["mode"] <= d.params["high"]):
                    raise InvalidSimulationRequestError(
                        f"Triangular distribution for '{d.symbol}' requires low <= mode <= high."
                    )

    @staticmethod
    def _sample_one(rng: random.Random, dist: DistributionSpec) -> float:
        if dist.distribution == "uniform":
            return rng.uniform(dist.params["low"], dist.params["high"])
        if dist.distribution == "normal":
            return rng.gauss(dist.params["mean"], dist.params["std"])
        return rng.triangular(dist.params["low"], dist.params["high"], dist.params["mode"])
