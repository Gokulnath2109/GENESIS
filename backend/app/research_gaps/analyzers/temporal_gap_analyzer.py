from datetime import UTC, datetime

from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.config import get_gap_config
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)


class TemporalGapAnalyzer(BaseGapAnalyzer):
    """Analyzes publication-year distribution for stale evidence or missing temporal metadata."""

    analyzer_name = "temporal_gap_analyzer"
    supported_categories = [GapCategory.TEMPORAL_GAP]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        cfg = get_gap_config()
        current_year = datetime.now(UTC).year

        dated_papers: list[tuple[int, dict]] = []
        missing_date_papers: list[dict] = []

        for p in context.papers:
            yr = p.get("publication_year")
            if isinstance(yr, int) and 1800 <= yr <= current_year + 1:
                dated_papers.append((yr, p))
            else:
                missing_date_papers.append(p)

        candidates: list[RawGapCandidate] = []
        if not dated_papers:
            return candidates

        years = [yr for yr, _ in dated_papers]
        max_year = max(years)
        min_year = min(years)

        if (current_year - max_year) >= cfg.temporal_stale_years:
            ev = [
                GapEvidenceItem(
                    source_type="literature_paper",
                    paper_id=p.get("paper_id"),
                    doi=p.get("doi"),
                    arxiv_id=p.get("arxiv_id"),
                    publication_year=yr,
                    text_excerpt=p.get("title"),
                    role=EvidenceRole.SUPPORTING,
                    rationale=f"Latest dated publication in corpus is from {yr}.",
                )
                for yr, p in dated_papers[:5]
            ]
            warnings: list[str] = []
            if missing_date_papers:
                warnings.append(
                    f"{len(missing_date_papers)} paper(s) lacked reliable publication_year metadata and were excluded from temporal bounds."
                )
            candidates.append(
                RawGapCandidate(
                    title=f"Outdated Evidence Coverage (Latest Study: {max_year})",
                    description=(
                        f"All dated publications in the retrieved corpus span {min_year}–{max_year}, "
                        f"indicating a {current_year - max_year}-year gap without recent verification."
                    ),
                    category=GapCategory.TEMPORAL_GAP,
                    scientific_concepts=list(context.keywords[:5]),
                    paper_ids=[str(p.get("paper_id")) for _, p in dated_papers if p.get("paper_id")],
                    supporting_evidence=ev,
                    detection_method=self.analyzer_name,
                    detection_rationale="All dated corpus publications precede the configured staleness threshold.",
                    is_explicit=False,
                    specificity_hint=62.0,
                    warnings=warnings,
                )
            )

        return candidates
