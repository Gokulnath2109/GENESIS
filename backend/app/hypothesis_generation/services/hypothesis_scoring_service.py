from app.hypothesis_generation.generators.base import RawHypothesisCandidate
from app.hypothesis_generation.schemas.evidence import HypothesisEvidenceItem
from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisContext,
    HypothesisScoreBreakdown,
)


def deduplicate_hypothesis_evidence(
    items: list[HypothesisEvidenceItem],
) -> list[HypothesisEvidenceItem]:
    seen: set[tuple[str | None, str | None, str | None, str | None, str | None, str | None]] = set()
    unique: list[HypothesisEvidenceItem] = []
    for item in items:
        key = (
            item.paper_id,
            item.document_id,
            item.claim_id,
            item.evidence_id,
            item.kg_node_id,
            (item.text_excerpt or "").strip()[:100] or None,
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


class HypothesisScoringService:
    """
    Deterministic, explainable 0-100 prioritization scoring engine.
    Scores measure prioritization quality, NOT probability that a hypothesis is true.
    """

    def score(
        self,
        candidate: RawHypothesisCandidate,
        context: HypothesisContext,
        *,
        quality_issues: list[str],
    ) -> tuple[float, HypothesisScoreBreakdown, str, list[str]]:
        sup = deduplicate_hypothesis_evidence(candidate.supporting_evidence)
        con = deduplicate_hypothesis_evidence(candidate.contradictory_evidence)

        independent_sources = len(
            {
                e.paper_id or e.document_id or e.kg_node_id or e.gap_id
                for e in sup
                if (e.paper_id or e.document_id or e.kg_node_id or e.gap_id)
            }
        )

        # 1. Evidence support (0-100) — never inflated by duplicate evidence
        evidence_support = min(100.0, independent_sources * 26.0 + (12.0 if sup else 0.0))
        warnings: list[str] = []
        if not sup:
            evidence_support = 0.0
            warnings.append("Missing supporting evidence; evidence support score set to 0.")

        # 2. Scientific plausibility (causal penalized if no mechanism/confounders)
        plausibility = 62.0
        if candidate.category == HypothesisCategory.CAUSAL:
            has_confounders = any(v.role == "confounding" for v in candidate.variables)
            plausibility = 68.0 if has_confounders else 48.0
        elif candidate.category == HypothesisCategory.CONTRADICTION_BASED:
            plausibility = 72.0
        if not sup:
            plausibility = min(plausibility, 35.0)

        # 3. Novelty estimate (explicitly corpus-relative; high novelty alone never guarantees high overall score)
        novelty_estimate = min(100.0, max(30.0, 82.0 - independent_sources * 7.0))

        # 4. Specificity
        specificity_score = min(
            100.0,
            30.0
            + min(len(candidate.variables) * 15.0, 40.0)
            + (15.0 if candidate.boundary_conditions else 0.0)
            + (15.0 if len(candidate.statement) >= 50 else 0.0),
        )

        # 5. Testability
        testability_score = min(
            100.0,
            (35.0 if candidate.variables else 0.0)
            + (30.0 if candidate.expected_observations else 0.0)
            + (20.0 if candidate.null_alternative else 10.0)
            + (15.0 if candidate.applicable_conditions else 0.0),
        )

        # 6. Falsifiability
        falsifiability_score = min(100.0, len(candidate.falsification_criteria) * 45.0)

        # 7. Gap relevance
        gap_relevance_score = 85.0 if candidate.source_gap_ids else 40.0

        # 8. Feasibility estimate
        feasibility_estimate = 70.0 if len(candidate.variables) <= 5 else 55.0

        # 9. Contradiction risk
        contradiction_risk = min(100.0, len(con) * 25.0)

        # Corpus coverage warning
        corpus_size = len(context.gaps) + len(context.papers) + len(context.extractions) + len(context.entities)
        if corpus_size < 3:
            warnings.append("Weak corpus coverage; prioritization score reflects limited evidence.")

        overall = (
            0.22 * evidence_support
            + 0.14 * plausibility
            + 0.08 * novelty_estimate
            + 0.15 * specificity_score
            + 0.15 * testability_score
            + 0.14 * falsifiability_score
            + 0.07 * gap_relevance_score
            + 0.05 * feasibility_estimate
            - 0.10 * contradiction_risk
            - min(20.0, len(quality_issues) * 5.0)
        )
        overall_score = round(max(0.0, min(100.0, overall)), 2)

        breakdown = HypothesisScoreBreakdown(
            evidence_support=round(evidence_support, 2),
            scientific_plausibility=round(plausibility, 2),
            novelty_estimate=round(novelty_estimate, 2),
            specificity_score=round(specificity_score, 2),
            testability_score=round(testability_score, 2),
            falsifiability_score=round(falsifiability_score, 2),
            gap_relevance_score=round(gap_relevance_score, 2),
            feasibility_estimate=round(feasibility_estimate, 2),
            contradiction_risk=round(contradiction_risk, 2),
            overall_prioritization_score=overall_score,
            formula_explanation=(
                "0.22*evidence_support + 0.14*plausibility + 0.08*novelty + 0.15*specificity + "
                "0.15*testability + 0.14*falsifiability + 0.07*gap_relevance + 0.05*feasibility "
                "- 0.10*contradiction_risk - quality_penalty (prioritization heuristic, not truth probability)"
            ),
        )
        explanation = (
            f"Prioritization score {overall_score}/100 based on {independent_sources} independent "
            f"supporting source(s), {len(candidate.falsification_criteria)} falsification criterion/criteria, "
            f"and {len(con)} contradicting item(s)."
        )
        return overall_score, breakdown, explanation, warnings
