from app.research_gaps.schemas.gap import GapEvidenceItem


class EvidenceAnalysisService:
    """Deduplicates evidence provenance and counts independent scientific sources."""

    def deduplicate_evidence(self, items: list[GapEvidenceItem]) -> list[GapEvidenceItem]:
        seen: set[tuple[str | None, str | None, str | None, str | None, str | None, str | None, str | None]] = set()
        unique: list[GapEvidenceItem] = []
        for item in items:
            key = (
                item.paper_id,
                item.document_id,
                item.claim_id,
                item.evidence_id,
                item.kg_node_id,
                item.kg_relationship_id,
                (item.text_excerpt or "").strip()[:120] or None,
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    def count_independent_sources(self, items: list[GapEvidenceItem]) -> int:
        source_keys: set[str] = set()
        for item in items:
            if item.paper_id:
                source_keys.add(f"paper:{item.paper_id}")
            elif item.document_id:
                source_keys.add(f"doc:{item.document_id}")
            elif item.kg_relationship_id:
                source_keys.add(f"rel:{item.kg_relationship_id}")
            elif item.kg_node_id:
                source_keys.add(f"node:{item.kg_node_id}")
        return len(source_keys)

    def has_traceable_provenance(self, items: list[GapEvidenceItem]) -> bool:
        return any(
            bool(
                item.paper_id
                or item.document_id
                or item.claim_id
                or item.evidence_id
                or item.kg_node_id
                or item.kg_relationship_id
            )
            for item in items
        )
