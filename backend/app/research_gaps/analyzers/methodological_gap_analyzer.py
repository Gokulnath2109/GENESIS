from collections import Counter

from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)

_COMPUTATIONAL_METHODS = {"DFT", "BVSE", "MD", "MC", "ML", "GNN"}
_EXPERIMENTAL_METHODS = {"EIS", "XRD", "SEM", "TEM", "XPS", "NMR", "ICP-OES", "GUIDE-SEQ", "CHANGE-SEQ"}


class MethodologicalGapAnalyzer(BaseGapAnalyzer):
    """Detects method concentration or missing experimental verification of computational methods."""

    analyzer_name = "methodological_gap_analyzer"
    supported_categories = [GapCategory.METHODOLOGICAL_GAP]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        method_entities = [
            e
            for e in context.entities
            if str(e.get("entity_type", "")) in ("ScientificMethod", "Algorithm", "Instrument")
        ]
        if not method_entities:
            return []

        counts: Counter[str] = Counter(str(e.get("canonical_name", "")) for e in method_entities)
        unique_methods = set(counts.keys())
        upper_methods = {m.upper() for m in unique_methods}
        candidates: list[RawGapCandidate] = []

        # Case 1: Computational methods present without experimental verification methods
        if (upper_methods & _COMPUTATIONAL_METHODS) and not (upper_methods & _EXPERIMENTAL_METHODS):
            ev = [
                GapEvidenceItem(
                    source_type="knowledge_graph_entity",
                    kg_node_id=str(e.get("entity_id")),
                    document_id=(e.get("source_document_ids") or [None])[0],
                    role=EvidenceRole.SUPPORTING,
                    rationale=f"Computational method '{e.get('canonical_name')}' identified without experimental validation methods in corpus.",
                )
                for e in method_entities[:4]
            ]
            candidates.append(
                RawGapCandidate(
                    title="Experimental Validation Gap for Computational Methods",
                    description=(
                        f"Current corpus relies on computational methods ({', '.join(sorted(unique_methods))}) "
                        "without documented experimental validation techniques."
                    ),
                    category=GapCategory.METHODOLOGICAL_GAP,
                    scientific_concepts=sorted(unique_methods),
                    entity_ids=[str(e.get("entity_id")) for e in method_entities],
                    document_ids=list(
                        {d for e in method_entities for d in (e.get("source_document_ids") or [])}
                    ),
                    supporting_evidence=ev,
                    detection_method=self.analyzer_name,
                    detection_rationale="Detected computational methods without corresponding experimental validation methods in corpus.",
                    is_explicit=False,
                    specificity_hint=72.0,
                )
            )

        # Case 2: Heavy reliance on a single method across multiple documents
        elif len(unique_methods) == 1 and len(context.extractions) >= 1:
            sole_method = next(iter(unique_methods))
            ev = [
                GapEvidenceItem(
                    source_type="knowledge_graph_entity",
                    kg_node_id=str(method_entities[0].get("entity_id")),
                    document_id=(method_entities[0].get("source_document_ids") or [None])[0],
                    role=EvidenceRole.SUPPORTING,
                    rationale=f"Single method '{sole_method}' dominates analyzed corpus.",
                )
            ]
            candidates.append(
                RawGapCandidate(
                    title=f"Single-Method Concentration ({sole_method})",
                    description=(
                        f"Analyzed evidence relies exclusively on '{sole_method}'; "
                        "cross-method benchmark comparisons are absent in the current corpus."
                    ),
                    category=GapCategory.METHODOLOGICAL_GAP,
                    scientific_concepts=[sole_method],
                    entity_ids=[str(method_entities[0].get("entity_id"))],
                    supporting_evidence=ev,
                    detection_method=self.analyzer_name,
                    detection_rationale="Only one distinct scientific method identified across analyzed entities.",
                    is_explicit=False,
                    specificity_hint=65.0,
                )
            )

        return candidates
