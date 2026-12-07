from datetime import UTC, datetime

from app.research_gaps.analyzers.base import RawGapCandidate
from app.research_gaps.config import get_gap_config
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    ConfidenceLevel,
    GapCategory,
    ScoreBreakdown,
)
from app.research_gaps.services.evidence_analysis_service import EvidenceAnalysisService


class GapScoringService:
    """
    Deterministic, explainable 0-100 scoring engine for research gap candidates.
    All scores are normalized heuristics, never calibrated probabilities.
    """

    def __init__(self, evidence_service: EvidenceAnalysisService | None = None) -> None:
        self.evidence_service = evidence_service or EvidenceAnalysisService()

    def score(
        self,
        candidate: RawGapCandidate,
        context: AnalysisCorpusContext,
    ) -> tuple[float, ConfidenceLevel, float, float, float, ScoreBreakdown, list[str]]:
        cfg = get_gap_config()
        sup = self.evidence_service.deduplicate_evidence(candidate.supporting_evidence)
        con = self.evidence_service.deduplicate_evidence(candidate.contradictory_evidence)

        independent_sources = self.evidence_service.count_independent_sources(sup)
        has_provenance = self.evidence_service.has_traceable_provenance(sup)

        # 1. Evidence strength (0-100) based on independent supporting sources
        evidence_strength = min(100.0, independent_sources * 28.0 + (15.0 if sup else 0.0))
        if not has_provenance:
            evidence_strength = min(evidence_strength, 20.0)

        # 2. Evidence quality (direct quotes / claim_id / page_number)
        direct_items = sum(1 for e in sup if e.text_excerpt and (e.page_number or e.claim_id))
        evidence_quality = (
            min(100.0, (direct_items / max(len(sup), 1)) * 85.0 + 15.0) if sup else 0.0
        )

        # 3. Source diversity across papers, documents, and KG nodes
        source_types = {e.source_type for e in sup}
        source_diversity = min(100.0, len(source_types) * 35.0)

        # 4. Corpus completeness
        total_corpus = len(context.papers) + len(context.extractions) + len(context.entities)
        corpus_completeness = min(100.0, total_corpus * 8.0)

        # 5. Contradictory penalty (0-35)
        contradictory_penalty = min(35.0, len(con) * 15.0)

        # 6. Recency factor
        current_year = datetime.now(UTC).year
        years = [e.publication_year for e in sup if e.publication_year]
        if years:
            newest = max(years)
            age = max(0, current_year - newest)
            recency_factor = max(20.0, 100.0 - age * 8.0)
        else:
            recency_factor = 50.0

        # 7. Specificity & explicit bonus
        specificity_factor = min(100.0, max(10.0, candidate.specificity_hint))
        explicit_bonus = 100.0 if candidate.is_explicit else 40.0

        # Weighted confidence score (0-100)
        raw_confidence = (
            0.30 * evidence_strength
            + 0.22 * evidence_quality
            + 0.13 * source_diversity
            + 0.12 * corpus_completeness
            + 0.13 * specificity_factor
            + 0.10 * explicit_bonus
            - contradictory_penalty
        )
        confidence_score = round(max(0.0, min(100.0, raw_confidence)), 2)

        warnings = list(candidate.warnings)
        if not has_provenance:
            confidence_score = min(confidence_score, 25.0)
            warnings.append("Provenance unavailable; confidence capped at 25.0.")
        if corpus_completeness < 30.0:
            warnings.append("Low corpus coverage; confidence reflects limited available sources.")

        if confidence_score < cfg.low_confidence_max:
            confidence_level = ConfidenceLevel.LOW
        elif confidence_score < cfg.moderate_confidence_max:
            confidence_level = ConfidenceLevel.MODERATE
        else:
            confidence_level = ConfidenceLevel.HIGH

        # Importance, novelty, and evidence coverage
        category_weight = {
            GapCategory.CONTRADICTION_GAP: 82.0,
            GapCategory.EXPLICIT_RESEARCH_GAP: 78.0,
            GapCategory.METHODOLOGICAL_GAP: 74.0,
            GapCategory.REPRODUCIBILITY_GAP: 72.0,
            GapCategory.THEMATIC_GAP: 66.0,
            GapCategory.TEMPORAL_GAP: 62.0,
            GapCategory.POPULATION_CONTEXT_GAP: 65.0,
            GapCategory.EVIDENCE_GAP: 64.0,
        }.get(candidate.category, 60.0)

        importance_score = round(
            min(100.0, 0.55 * category_weight + 0.25 * specificity_factor + 0.20 * evidence_strength),
            2,
        )
        novelty_estimate = round(
            min(100.0, max(25.0, 85.0 - independent_sources * 8.0 + (10.0 if not candidate.is_explicit else 0.0))),
            2,
        )
        evidence_coverage = round(
            min(100.0, 0.50 * corpus_completeness + 0.50 * evidence_strength),
            2,
        )

        breakdown = ScoreBreakdown(
            evidence_strength=round(evidence_strength, 2),
            independent_source_count=independent_sources,
            evidence_quality=round(evidence_quality, 2),
            contradictory_penalty=round(contradictory_penalty, 2),
            research_coverage=round(evidence_coverage, 2),
            source_diversity=round(source_diversity, 2),
            recency_factor=round(recency_factor, 2),
            specificity_factor=round(specificity_factor, 2),
            explicit_vs_inferred_bonus=round(explicit_bonus, 2),
            corpus_completeness=round(corpus_completeness, 2),
            formula_explanation=(
                "0.30*evidence_strength + 0.22*evidence_quality + 0.13*source_diversity + "
                "0.12*corpus_completeness + 0.13*specificity + 0.10*explicit_bonus - contradictory_penalty"
            ),
        )

        return (
            confidence_score,
            confidence_level,
            importance_score,
            novelty_estimate,
            evidence_coverage,
            breakdown,
            list(dict.fromkeys(warnings)),
        )
