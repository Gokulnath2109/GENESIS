# Module 10 — Scientific Simulation Engine

## Overview
Module 10 (`app.scientific_simulation`) executes validated algebraic, ordinary differential equation (ODE), discrete-time, parameter-sweep, and Monte Carlo stochastic models using AST-whitelisted SymPy expressions without `eval()` or `exec()`.

## Scientific Integrity Guarantees
- Every simulation output carries `is_simulated = true` and an explicit disclaimer that predictions are not experimental observations.
- Numerical verification (`NUMERICALLY_VERIFIED`) is strictly separated from experimental comparison (`EXPERIMENTALLY_COMPARED`).
- PDE solvers (`PARTIAL_DIFFERENTIAL_EQUATION`) and PDE boundary conditions (`dirichlet_unsupported`/`neumann_unsupported`) are explicitly rejected as unsupported rather than faked.

## Supported Solvers & Capabilities
- `AlgebraicSolver` (`direct_algebraic`): Sequential equation evaluation, dimensional checks (Module 08), and domain bounds.
- `ODESolver` (`euler`, `rk4`): Coupled first-order initial-value problems, step-halving convergence checks, overflow/NaN guards, and bounded output downsampling.
- `DiscreteSolver` (`discrete_step`): Coupled recurrence / difference equations.
- `StochasticSolver` (`monte_carlo`): Reproducible `random.Random(seed)` sampling over `uniform`, `normal`, and `triangular` distributions with quantile summaries (`p05`, `p50`, `p95`) and failed-sample reporting.
- `ParameterSweepService`: Linear, logarithmic, and explicit parameter grids bounded by `simulation_max_sweep_combinations`.

## API Endpoints
- `POST /api/v1/simulations/models`
- `POST /api/v1/simulations`
- `GET /api/v1/simulations`
- `GET /api/v1/simulations/{simulation_id}`
- `GET /api/v1/simulations/{simulation_id}/results`
- `GET /api/v1/simulations/{simulation_id}/status`
- `POST /api/v1/simulations/{simulation_id}/cancel`
- `POST /api/v1/simulations/compare`
- `POST /api/v1/simulations/parameter-sweep`
- `GET /api/v1/simulations/{simulation_id}/reproducibility`

## Agent & Persistence
- Agent: `ScientificSimulationAgent` (`agt-sim-real-08`, capability `COMPUTATIONAL_SIMULATION`)
- Database: `simulation_models` and `simulation_jobs` tables via Alembic migration `0007_scientific_simulation`
