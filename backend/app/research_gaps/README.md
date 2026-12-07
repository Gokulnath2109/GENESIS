# PROJECT GENESIS — Module 06: Research Gap Discovery Engine

Identifies, scores, validates, and explains scientific research gaps and downstream research opportunities by synthesizing outputs from **Module 03 (Literature)**, **Module 04 (Document Intelligence)**, and **Module 05 (Knowledge Graph)**.

## Architecture

- **Analyzers (`analyzers/`)**:
  - `ExplicitGapAnalyzer` (`EXPLICIT_RESEARCH_GAP`)
  - `ThematicGapAnalyzer` (`THEMATIC_GAP`)
  - `MethodologicalGapAnalyzer` (`METHODOLOGICAL_GAP`)
  - `TemporalGapAnalyzer` (`TEMPORAL_GAP`)
  - `ContradictionGapAnalyzer` (`CONTRADICTION_GAP`)
  - `PopulationContextGapAnalyzer` (`POPULATION_CONTEXT_GAP`)
  - `EvidenceGapAnalyzer` (`EVIDENCE_GAP`, `REPRODUCIBILITY_GAP`)
- **Services (`services/`)**:
  - `EvidenceAnalysisService`: Deduplicates evidence provenance and counts independent sources.
  - `GapScoringService`: Deterministic 0–100 scoring (`0.30*evidence_strength + 0.22*evidence_quality + 0.13*source_diversity + 0.12*corpus_completeness + 0.13*specificity + 0.10*explicit_bonus - contradictory_penalty`), capping unprovenanced candidates at `25.0`.
  - `GapValidationService`: Enforces controlled state transitions (`PROPOSED`, `NEEDS_MORE_EVIDENCE`, `UNDER_REVIEW`, `SUPPORTED`, `REJECTED`).
  - `ResearchOpportunityService`: Generates structured `ResearchOpportunity` records for **Module 07 (Hypothesis Generation Engine)**.
- **Persistence (`repositories/gap_repository.py`, Alembic `0003_research_gaps`)**: Stores `ResearchGapModel` records in SQLite (dev/test) or PostgreSQL (prod).
- **Agent (`agent.py`)**: `ResearchGapDiscoveryAgent` implementing `BaseAgent` and registered in `AgentRegistry`.

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/research_gaps -v
```
