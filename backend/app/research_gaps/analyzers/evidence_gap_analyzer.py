from app.research_gaps.analyzers.base import BaseGapAnalyzer, RawGapCandidate
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
)


class EvidenceGapAnalyzer(BaseGapAnalyzer):
    """Detects single-source evidence concentration and limited independent replication."""

    analyzer_name = "evidence_gap_analyzer"
    supported_categories = [
        GapCategory.EVIDENCE_GAP,
        GapCategory.REPRODUCIBILITY_GAP,
    ]

    async def analyze(self, context: AnalysisCorpusContext) -> list[RawGapCandidate]:
        candidates: list[RawGapCandidate] = []
        total_sources = len(context.papers) + len(context.extractions)
        if total_sources == 0:
            return candidates

        # 1. Sparse corpus / single-study evidence gap
        if len(context.extractions) == 1:
            ext = context.extractions[0]
            doc_id = str(ext.get("document_id") or "")
            claims = [
                c for c in (ext.get("claims") or []) if c.get("validation_status") != "rejected"
            ]
            if claims:
                first_claim = claims[0]
                ev = GapEvidenceItem(
                    source_type="document_claim",
                    document_id=doc_id,
                    claim_id=first_claim.get("claim_id"),
                    page_number=first_claim.get("page_number"),
                    text_excerpt=first_claim.get("claim_text"),
                    role=EvidenceRole.SUPPORTING,
                    rationale="Primary claim currently supported by only one processed document in corpus.",
                )
                candidates.append(
                    RawGapCandidate(
                        title="Limited Independent Replication (Single-Document Evidence)",
                        description=(
                            f"Extracted claims for '{context.research_question}' currently rest on a "
                            "single processed document in the GENESIS corpus without independent replication."
                        ),
                        category=GapCategory.REPRODUCIBILITY_GAP,
                        scientific_concepts=list(context.keywords[:5]),
                        document_ids=[doc_id] if doc_id else [],
                        supporting_evidence=[ev],
                        detection_method=self.analyzer_name,
                        detection_rationale="Only one processed document backs the extracted claims in the current corpus.",
                        is_explicit=False,
                        specificity_hint=60.0,
                        warnings=[
                            "Reflects current GENESIS corpus coverage; additional literature retrieval may supply independent studies."
                        ],
                    )
                )

        # 2. Assertions supported by only one evidence passage and never human-verified
        single_ev_assertions = [
            a
            for a in context.assertions
            if len(a.get("evidence_ids") or []) <= 1
            and a.get("verification_status") in ("candidate", "evidence_supported")
        ]
        if single_ev_assertions:
            sample = single_ev_assertions[0]
            ev = GapEvidenceItem(
                source_type="knowledge_graph_relationship",
                kg_relationship_id=sample.get("assertion_id"),
                document_id=sample.get("source_document_id"),
                text_excerpt=(sample.get("supporting_passages") or [None])[0],
                role=EvidenceRole.SUPPORTING,
                rationale="Graph relationship assertion currently relies on a single evidence passage.",
            )
            candidates.append(
                RawGapCandidate(
                    title="Low Evidence Density on Key Knowledge Graph Assertions",
                    description=(
                        f"{len(single_ev_assertions)} relationship assertion(s) in the knowledge graph "
                        "are backed by <= 1 evidence passage and lack independent verification."
                    ),
                    category=GapCategory.EVIDENCE_GAP,
                    scientific_concepts=list(context.keywords[:5]),
                    entity_ids=[
                        str(sample.get("subject_entity_id")),
                        str(sample.get("object_entity_id")),
                    ],
                    document_ids=(
                        [str(sample.get("source_document_id"))]
                        if sample.get("source_document_id")
                        else []
                    ),
                    supporting_evidence=[ev],
                    detection_method=self.analyzer_name,
                    detection_rationale="Detected knowledge graph assertions with single-passage evidence coverage.",
                    is_explicit=False,
                    specificity_hint=66.0,
                )
            )

        return candidates
