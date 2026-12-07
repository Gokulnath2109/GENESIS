import hashlib

from app.document_intelligence.schemas import DocumentExtractionResult
from app.knowledge_graph.exceptions import GraphIngestionError
from app.knowledge_graph.schemas import (
    EvidencePassageNode,
    GraphDocumentNode,
    GraphPaperNode,
    KnowledgeIngestionBundle,
)
from app.literature.schemas import Paper


def build_bundle_from_module04(
    extraction: DocumentExtractionResult,
    *,
    paper: Paper | None = None,
    research_id: str | None = None,
) -> KnowledgeIngestionBundle:
    """Maps real Module 04 DocumentExtractionResult (+ optional Module 03 Paper) into Module 05."""
    if not extraction.document_id:
        raise GraphIngestionError("DocumentExtractionResult is missing document_id.")

    effective_research_id = research_id or extraction.research_id

    paper_node: GraphPaperNode | None = None
    if paper is not None:
        paper_node = GraphPaperNode(
            paper_id=paper.paper_id,
            title=paper.title,
            doi=paper.doi,
            arxiv_id=paper.arxiv_id,
            publication_year=paper.publication_year,
            venue=paper.venue,
            authors=[a.name for a in paper.authors],
        )
    elif extraction.metadata.title:
        paper_node = GraphPaperNode(
            paper_id=extraction.source_paper_id or f"doc-paper:{extraction.document_id}",
            title=extraction.metadata.title,
            authors=list(extraction.metadata.authors),
        )

    doc_node = GraphDocumentNode(
        document_id=extraction.document_id,
        research_id=effective_research_id,
        source_paper_id=extraction.source_paper_id or (paper_node.paper_id if paper_node else None),
        filename=extraction.metadata.title or f"{extraction.document_id}.pdf",
        page_count=extraction.metadata.page_count,
        extraction_status=extraction.extraction_status,
    )

    evidence_passages: list[EvidencePassageNode] = []
    seen_ev: set[str] = set()
    for claim in extraction.claims:
        if claim.validation_status == "rejected":
            continue
        ev_seed = f"{extraction.document_id}|{claim.page_number}|{claim.supporting_passage}"
        ev_id = "ev-" + hashlib.sha256(ev_seed.encode("utf-8")).hexdigest()[:16]
        if ev_id in seen_ev:
            continue
        seen_ev.add(ev_id)
        evidence_passages.append(
            EvidencePassageNode(
                evidence_id=ev_id,
                document_id=extraction.document_id,
                research_id=effective_research_id,
                page_number=claim.page_number,
                section_name=claim.section_name,
                passage_text=claim.supporting_passage,
                character_start=claim.character_start,
                character_end=claim.character_end,
            )
        )

    # Also include entity source passages as evidence passages if no claims covered them
    for ent in extraction.entities:
        ev_seed = f"{extraction.document_id}|{ent.page_number}|{ent.source_passage}"
        ev_id = "ev-" + hashlib.sha256(ev_seed.encode("utf-8")).hexdigest()[:16]
        if ev_id in seen_ev:
            continue
        seen_ev.add(ev_id)
        evidence_passages.append(
            EvidencePassageNode(
                evidence_id=ev_id,
                document_id=extraction.document_id,
                research_id=effective_research_id,
                page_number=ent.page_number,
                passage_text=ent.source_passage,
                character_start=ent.character_start,
                character_end=ent.character_end,
            )
        )

    return KnowledgeIngestionBundle(
        research_id=effective_research_id,
        paper=paper_node,
        document=doc_node,
        sections=[s.model_dump(mode="json") for s in extraction.sections],
        entities=[e.model_dump(mode="json") for e in extraction.entities],
        claims=[c.model_dump(mode="json") for c in extraction.claims if c.validation_status != "rejected"],
        evidence_passages=evidence_passages,
        tables=[t.model_dump(mode="json") for t in extraction.tables],
        figures=[f.model_dump(mode="json") for f in extraction.figures],
        equations=[eq.model_dump(mode="json") for eq in extraction.equations],
        references=[r.model_dump(mode="json") for r in extraction.references],
        extraction_metadata={
            "extractor_versions": extraction.extractor_versions,
            "extraction_status": extraction.extraction_status,
        },
    )
