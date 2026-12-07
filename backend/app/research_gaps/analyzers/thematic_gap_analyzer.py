from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)


class ThematicGapAnalyzer(BaseGapAnalyzer):
    """
    Identifies under-connected entity pairs in the Module 05 Knowledge Graph.
    Never treats a missing graph edge as proof of absence; explicitly warns
    about graph and corpus incompleteness.
    """

    analyzer_name = "thematic_gap_analyzer"
    supported_categories = [GapCategory.THEMATIC_GAP]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        entities = context.entities
        assertions = context.assertions
        if len(entities) < 2:
            return []

        connected_pairs: set[tuple[str, str]] = set()
        for a in assertions:
            s = str(a.get("subject_entity_id") or "")
            o = str(a.get("object_entity_id") or "")
            if s and o:
                connected_pairs.add((s, o))
                connected_pairs.add((o, s))

        materials_or_compounds = [
            e
            for e in entities
            if str(e.get("entity_type", "")) in ("Material", "ChemicalCompound", "Organism", "Protein")
        ]
        methods_or_props = [
            e
            for e in entities
            if str(e.get("entity_type", ""))
            in ("ScientificMethod", "Algorithm", "ScientificProperty", "ScientificConcept")
        ]

        candidates: list[RawGapCandidate] = []
        for subj in materials_or_compounds[:6]:
            for obj in methods_or_props[:6]:
                sid = str(subj["entity_id"])
                oid = str(obj["entity_id"])
                if sid == oid or (sid, oid) in connected_pairs:
                    continue

                ev_list = [
                    GapEvidenceItem(
                        source_type="knowledge_graph_entity",
                        kg_node_id=sid,
                        document_id=(subj.get("source_document_ids") or [None])[0],
                        paper_id=(subj.get("source_paper_ids") or [None])[0],
                        role=EvidenceRole.CONTEXTUAL,
                        rationale=f"Entity '{subj.get('canonical_name')}' is present in the corpus graph.",
                    ),
                    GapEvidenceItem(
                        source_type="knowledge_graph_entity",
                        kg_node_id=oid,
                        document_id=(obj.get("source_document_ids") or [None])[0],
                        paper_id=(obj.get("source_paper_ids") or [None])[0],
                        role=EvidenceRole.CONTEXTUAL,
                        rationale=f"Entity '{obj.get('canonical_name')}' is present in the corpus graph.",
                    ),
                ]
                candidates.append(
                    RawGapCandidate(
                        title=(
                            f"Underexplored Link: {subj.get('canonical_name')} "
                            f"and {obj.get('canonical_name')}"
                        ),
                        description=(
                            f"Both '{subj.get('canonical_name')}' ({subj.get('entity_type')}) and "
                            f"'{obj.get('canonical_name')}' ({obj.get('entity_type')}) appear in the "
                            "research corpus, but no verified relationship assertion currently links them."
                        ),
                        category=GapCategory.THEMATIC_GAP,
                        scientific_concepts=[
                            str(subj.get("canonical_name")),
                            str(obj.get("canonical_name")),
                        ],
                        entity_ids=[sid, oid],
                        document_ids=list(
                            {
                                d
                                for ent in (subj, obj)
                                for d in (ent.get("source_document_ids") or [])
                            }
                        ),
                        supporting_evidence=ev_list,
                        detection_method=self.analyzer_name,
                        detection_rationale=(
                            "Inferred thematic gap from disconnected graph entities; "
                            "missing edge may reflect corpus or extraction incompleteness."
                        ),
                        is_explicit=False,
                        specificity_hint=60.0,
                        warnings=[
                            "Inferred from missing knowledge graph edge; does not prove absence of published studies."
                        ],
                    )
                )
                if len(candidates) >= 5:
                    return candidates

        return candidates
