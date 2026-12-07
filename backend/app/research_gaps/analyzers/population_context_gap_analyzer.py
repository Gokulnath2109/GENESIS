import re

from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)

_TEMP_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:K|°C)\b")


class PopulationContextGapAnalyzer(BaseGapAnalyzer):
    """Detects narrow operating/experimental condition coverage from actual extracted measurements."""

    analyzer_name = "population_context_gap_analyzer"
    supported_categories = [GapCategory.POPULATION_CONTEXT_GAP]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        temps_found: dict[str, tuple[str, int | None]] = {}

        for ext in context.extractions:
            doc_id = str(ext.get("document_id") or "")
            for claim in ext.get("claims") or []:
                if claim.get("validation_status") == "rejected":
                    continue
                text = str(claim.get("claim_text") or "")
                for m in _TEMP_RE.finditer(text):
                    temps_found[m.group(0)] = (doc_id, claim.get("page_number"))

        if len(temps_found) != 1 or not context.extractions:
            return []

        sole_temp, (doc_id, page_num) = next(iter(temps_found.items()))
        ev = GapEvidenceItem(
            source_type="document_extraction",
            document_id=doc_id,
            page_number=page_num,
            text_excerpt=f"Observed temperature condition: {sole_temp}",
            role=EvidenceRole.SUPPORTING,
            rationale=f"Extracted claims only report measurements at {sole_temp}.",
        )
        return [
            RawGapCandidate(
                title=f"Narrow Operating Condition Coverage (Only {sole_temp} Observed)",
                description=(
                    f"Available document claims only report experimental measurements at {sole_temp}; "
                    "generalizability across broader temperature regimes is not established in the corpus."
                ),
                category=GapCategory.POPULATION_CONTEXT_GAP,
                scientific_concepts=[sole_temp, *context.keywords[:3]],
                document_ids=[doc_id] if doc_id else [],
                supporting_evidence=[ev],
                detection_method=self.analyzer_name,
                detection_rationale="Detected single operating temperature condition across verified claims.",
                is_explicit=False,
                specificity_hint=64.0,
            )
        ]
