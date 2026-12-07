# Module 09 — Experiment Design Engine

## Overview
Module 09 (`app.experiment_design`) transforms structured hypotheses (Module 07) and mathematical analyses (Module 08) into reproducible, scientifically defensible experiment designs, DOE matrices, prospective sample-size plans, measurement plans, statistical analysis plans, feasibility assessments, and safety/ethics review specifications.

## Fundamental Scientific Principle
An experiment design is a **proposed plan** (`execution_status = "PROPOSED_NOT_EXECUTED"`), never evidence that an experiment has been conducted or that a hypothesis is true. GENESIS never fabricates sample sizes, instrument precisions, resource availability, or safety approvals.

## Supported Study Categories
1. `CONTROLLED_EXPERIMENT`
2. `OBSERVATIONAL_STUDY`
3. `COMPARATIVE_STUDY`
4. `FACTORIAL_DESIGN` (full factorial, two-level, fractional `2^(k-1)` with explicit alias disclosure)
5. `LONGITUDINAL_STUDY`
6. `COMPUTATIONAL_EXPERIMENT` (handoff specs for Module 10)
7. `REPRODUCIBILITY_STUDY`
8. `OPTIMIZATION_DESIGN` (face-centered response surface / OFAT with explicit limitations)

## API Endpoints
- `POST /api/v1/experiments/design`
- `GET /api/v1/experiments`
- `GET /api/v1/experiments/{design_id}`
- `POST /api/v1/experiments/compare`
- `POST /api/v1/experiments/{design_id}/refine`
- `PATCH /api/v1/experiments/{design_id}/review`
- `GET /api/v1/hypotheses/{hypothesis_id}/experiments`

## Agent & Persistence
- Agent: `ExperimentDesignAgent` (`agt-exp-real-07`, capability `EXPERIMENT_DESIGN`)
- Database: `experiment_designs` table via Alembic migration `0006_experiment_design`
