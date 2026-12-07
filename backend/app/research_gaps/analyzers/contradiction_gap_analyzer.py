from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)


class ContradictionGapAnalyzer(BaseGapAnalyzer):
    """Transforms Module 05 contradiction candidates into explainable contradiction gaps."""

    analyzer_name = "contradiction_gap_analyzer"
    supported_categories = [GapCategory.CONTRADICTION_GAP]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        candidates: list[RawGapCandidate] = []
        for contra in context.contradictions:
            claim_a = contra.get("claim_a") or {}
            claim_b = contra.get("claim_b") or {}
            pair = contra.get("entity_pair") or ["entity", "entity"]
            concept = str(pair[0]) if pair else "scientific concept"

            ev_a = GapEvidenceItem(
                source_type="document_claim",
                document_id=claim_a.get("document_id"),
                claim_id=claim_a.get("claim_id"),
                page_number=claim_a.get("page_number"),
                section_name=claim_a.get("section_name"),
                text_excerpt=claim_a.get("claim_text"),
                role=EvidenceRole.SUPPORTING,
                rationale="Primary claim in competing evidence pair.",
            )
            ev_b = GapEvidenceItem(
                source_type="document_claim",
                document_id=claim_b.get("document_id"),
                claim_id=claim_b.get("claim_id"),
                page_number=claim_b.get("page_number"),
                section_name=claim_b.get("section_name"),
                text_excerpt=claim_b.get("claim_text"),
                role=EvidenceRole.CONTRADICTING,
                rationale="Opposing claim requiring experimental condition comparison.",
            )

            doc_ids = [
                d
                for d in (claim_a.get("document_id"), claim_b.get("document_id"))
                if d
            ]
            candidates.append(
                RawGapCandidate(
                    title=f"Conflicting Findings on {concept}",
                    description=str(
                        contra.get("explanation")
                        or f"Opposing claims identified regarding '{concept}' across documents."
                    ),
                    category=GapCategory.CONTRADICTION_GAP,
                    scientific_concepts=[concept],
                    document_ids=list(dict.fromkeys(doc_ids)),
                    supporting_evidence=[ev_a],
                    contradictory_evidence=[ev_b],
                    detection_method=self.analyzer_name,
                    detection_rationale="Derived from Module 05 ContradictionCandidateService; requires condition/method comparison.",
                    is_explicit=False,
                    specificity_hint=78.0,
                    warnings=[
                        "Contradiction candidate is not a proven contradiction; experimental conditions may differ."
                    ],
                )
            )
        return candidates
