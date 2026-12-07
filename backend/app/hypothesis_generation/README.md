# PROJECT GENESIS — Module 07: Hypothesis Generation Engine

Transforms validated **Module 06** research gaps, **Module 04** document claims, and **Module 05** knowledge graph entities into structured, falsifiable scientific hypotheses compatible with **Module 08 (Mathematical Reasoning)** and **Module 09 (Experiment Design)**.

## Hypothesis Categories

- `CAUSAL` (cause, effect, confounders, falsification)
- `CORRELATIONAL` (measurable association without claiming causation)
- `MECHANISTIC` (proposed mechanism explicitly marked `mechanism_is_speculative=True`)
- `COMPARATIVE` (head-to-head controlled comparison)
- `PREDICTIVE` (measurable directional predictions without fabricated numbers)
- `METHODOLOGICAL` (triangulation & reliability improvements)
- `BOUNDARY_CONDITION` (operating regime sensitivity)
- `CONTRADICTION_BASED` (reconciling competing claims via protocol/condition differences)

## Scoring & Governance

- Deterministic 0–100 prioritization score (`HypothesisScoringService`) combining `evidence_support`, `scientific_plausibility`, `novelty_estimate`, `specificity_score`, `testability_score`, `falsifiability_score`, `gap_relevance_score`, `feasibility_estimate`, and `contradiction_risk`.
- Scores represent prioritization heuristics, **never** truth probabilities.
- Human review transitions (`GENERATED`, `NEEDS_MORE_EVIDENCE`, `UNDER_REVIEW`, `APPROVED`, `REJECTED`, `NEEDS_REVISION`, `SUPERSEDED`) and refinement versioning (`POST /hypotheses/{id}/refine`) preserve original statements and evidence provenance.

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/hypothesis_generation -v
```
