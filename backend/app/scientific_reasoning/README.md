# Module 08 — Scientific Reasoning & Mathematical Analysis Engine

## Overview
Module 08 (`app.scientific_reasoning`) provides local-first, deterministic symbolic math, numerical evaluation, dimensional analysis, statistical hypothesis testing, first-order uncertainty propagation, local sensitivity analysis, and constraint checking for PROJECT GENESIS.

## Security & Scientific Integrity Guarantees
- **No arbitrary code execution**: Expressions are parsed through a strict AST whitelist (`validate_safe_ast`) and SymPy's safe parser without `eval()`, `exec()`, or attribute/dunder access.
- **No fabricated equations or data**: When equations or numeric values are missing, GENESIS reports `INSUFFICIENT_PARAMETERS` or `PARTIALLY_ANALYZED` with explicit `missing_parameters` rather than inventing values.
- **Honest scope**: Mathematical and dimensional consistency do not establish physical or experimental truth.

## Architecture
- `engines/symbolic_engine.py`: AST-validated SymPy symbolic simplification, expansion, factoring, differentiation, integration, equation solving, and linear systems.
- `engines/numerical_engine.py`: Finite-real expression evaluation, bisection/secant root finding with convergence tracking, and adaptive Simpson numerical integration.
- `engines/dimensional_analysis_engine.py`: SI base-dimension vector arithmetic, affine temperature conversion (`K`/`degC`/`degF`), equation consistency checks, and dimensionless checks for transcendental functions.
- `engines/statistical_engine.py`: Descriptive statistics, Pearson & Spearman correlations, OLS linear regression, independent & paired t-tests with assumption disclosures.
- `engines/uncertainty_engine.py`: First-order Taylor series uncertainty propagation assuming independent inputs.
- `engines/sensitivity_engine.py`: Local partial-derivative sensitivities, normalized elasticities, and one-at-a-time perturbations.
- `engines/constraint_engine.py`: Mathematical validity, unit consistency, physical bounds, and domain applicability checks (`PASS` / `FAIL` / `UNKNOWN`).
- `services/hypothesis_reasoning_service.py`: Integrates Module 07 (`HypothesisRepository`) with all reasoning engines.
- `agent.py`: `ScientificReasoningAgent` (`agt-math-real-06`, capability `MATHEMATICAL_REASONING`).
- `api/routes.py`: FastAPI endpoints under `/api/v1/scientific-reasoning/*`.
