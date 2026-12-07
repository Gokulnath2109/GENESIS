# Module 11 — Scientific Criticism & Agent Debate Engine

## Overview
Module 11 (`app.scientific_criticism`) provides an independent, deterministic, multi-perspective scientific criticism and bounded debate layer over hypotheses (Module 07), mathematical analyses (Module 08), experiment designs (Module 09), and simulation results (Module 10).

## Scientific Integrity Guarantees
- **Consensus is not truth**: Agreement between reviewers summarizes artifact consistency and never establishes experimental confirmation.
- **No fabricated citations or failures**: Criticisms cite actual target IDs and observed field/verification states; missing evidence is flagged as `MISSING`.
- **Prompt-injection protection**: Untrusted document/hypothesis text is sanitized (`sanitize_untrusted_text`) and treated strictly as data.
- **Human governance**: Human review decisions derive reviewer identity solely from the authenticated user (`current_user.email`) with enforced state transitions.

## Implemented Reviewer Roles
1. `METHODOLOGY` (`MethodologyReviewer`)
2. `MATHEMATICAL` (`MathematicalReviewer`)
3. `STATISTICAL` (`StatisticalReviewer`)
4. `EXPERIMENTAL_DESIGN` (`ExperimentalDesignReviewer`)
5. `SIMULATION` (`SimulationReviewer`)
6. `LITERATURE` (`LiteratureReviewer`)
7. `REPRODUCIBILITY` (`ReproducibilityReviewer`)
8. `ALTERNATIVE_EXPLANATION` (`AlternativeExplanationReviewer`)
9. `SAFETY_ETHICS` (`SafetyEthicsReviewer`)

## API Endpoints
- `POST /api/v1/scientific-reviews`
- `POST /api/v1/scientific-reviews/{review_id}/run`
- `GET /api/v1/scientific-reviews`
- `GET /api/v1/scientific-reviews/{review_id}`
- `GET /api/v1/scientific-reviews/{review_id}/criticisms`
- `POST /api/v1/scientific-reviews/{review_id}/criticisms/{criticism_id}/rebuttals`
- `GET /api/v1/scientific-reviews/{review_id}/debate`
- `GET /api/v1/scientific-reviews/{review_id}/assessment`
- `PATCH /api/v1/scientific-reviews/{review_id}/human-review`
- `POST /api/v1/scientific-reviews/{review_id}/reassess`

## Agent & Persistence
- Agent: `ScientificCriticismAgent` (`agt-crit-real-09`, capability `SCIENTIFIC_CRITIQUE`)
- Database: `scientific_reviews` table via Alembic migration `0008_scientific_criticism`
