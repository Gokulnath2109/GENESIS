# Module 12 — Scientific Validation Engine

## Overview
Module 12 (`app.scientific_validation`) provides independent, multi-level scientific validation across claims, hypotheses (Module 07), mathematical analyses (Module 08), statistical datasets, experiment designs (Module 09), simulations (Module 10), and criticisms (Module 11).

## Scientific Integrity Guarantees
- **Verification vs. Validation**: Numerical solver verification (`SIM-01`) is strictly separated from empirical/experimental validation (`EXP-02`, `SIM-02`).
- **Non-compensatory aggregation**: A `BLOCKING` failure cannot be overridden by passing checks on unrelated criteria.
- **Missing info never passes**: Missing evidence, parameters, or observations yield `INCONCLUSIVE` or `PARTIAL`, never `PASS`.
- **Immutable history**: Revalidation creates a new version (`previous_validation_id`) and marks the prior run `SUPERSEDED` (`superseded_by`) without overwriting prior failures.

## 8 Validation Levels
1. `STRUCTURAL`
2. `PROVENANCE`
3. `EVIDENCE`
4. `MATHEMATICAL` (replays Module 08 dimensional & numerical checks)
5. `STATISTICAL` (replays Module 08 statistical tests on raw data)
6. `EXPERIMENTAL` (separates `PROPOSED_NOT_EXECUTED` from supplied empirical observations)
7. `SIMULATION` (checks convergence and RMSE against supplied observations)
8. `REPRODUCIBILITY`

## API Endpoints
- `POST /api/v1/validations`
- `POST /api/v1/validations/{validation_id}/run`
- `GET /api/v1/validations`
- `GET /api/v1/validations/{validation_id}`
- `GET /api/v1/validations/{validation_id}/results`
- `GET /api/v1/validations/{validation_id}/status`
- `PATCH /api/v1/validations/{validation_id}/review`
- `POST /api/v1/validations/compare`
- `POST /api/v1/validations/{validation_id}/revalidate`
- `GET /api/v1/validation-targets/{target_type}/{target_id}/history`

## Agent & Persistence
- Agent: `ScientificValidationAgent` (`agt-val-real-10`, capability `EVIDENCE_VALIDATION`)
- Database: `scientific_validations` table via Alembic migration `0009_scientific_validation`
