import hashlib
import re

from app.knowledge_graph.ontology import ScientificPredicate, VerificationStatus
from app.knowledge_graph.schemas import (
    EvidencePassageNode,
    GraphEntityNode,
    RelationshipAssertion,
)

_PREDICATE_PATTERNS: list[tuple[re.Pattern[str], ScientificPredicate, float]] = [
    (re.compile(r"\b(?:inhibit|inhibits|inhibited|suppress|suppresses)\b", re.IGNORECASE), ScientificPredicate.INHIBITS, 0.78),
    (re.compile(r"\b(?:activate|activates|activated|promote|enhances|stabilizes)\b", re.IGNORECASE), ScientificPredicate.ACTIVATES, 0.75),
    (re.compile(r"\b(?:measured\s+by|characterized\s+by|evaluated\s+by|analyzed\s+by)\b", re.IGNORECASE), ScientificPredicate.MEASURED_BY, 0.82),
    (re.compile(r"\b(?:using|used\s+to|via|synthesized\s+by)\b", re.IGNORECASE), ScientificPredicate.USES_METHOD, 0.72),
    (re.compile(r"\b(?:produces|yields|generates|achieved)\b", re.IGNORECASE), ScientificPredicate.PRODUCES, 0.72),
    (re.compile(r"\b(?:compared\s+with|higher\s+than|lower\s+than|versus)\b", re.IGNORECASE), ScientificPredicate.COMPARED_WITH, 0.70),
    (re.compile(r"\b(?:contradicts|conflicts\s+with|inconsistent\s+with)\b", re.IGNORECASE), ScientificPredicate.CONTRADICTS, 0.76),
    (re.compile(r"\b(?:correlates\s+with|correlated\s+with)\b", re.IGNORECASE), ScientificPredicate.CORRELATES_WITH, 0.72),
]


class RelationshipExtractionService:
    """
    Rule-based relationship extraction over verified evidence passages.
    Only asserts evidence-supported predicates when an explicit verb pattern
    connects two distinct entities inside the same passage.
    """

    def extract_from_passages(
        self,
        *,
        entities: list[GraphEntityNode],
        passages: list[EvidencePassageNode],
        document_id: str,
        research_id: str | None = None,
    ) -> list[RelationshipAssertion]:
        assertions: list[RelationshipAssertion] = []
        seen_ids: set[str] = set()

        for passage in passages:
            text_lower = passage.passage_text.lower()
            matched_entities: list[tuple[int, GraphEntityNode]] = []
            for ent in entities:
                terms = [ent.canonical_name.lower(), ent.original_name.lower(), *(a.lower() for a in ent.aliases)]
                positions = [text_lower.find(t) for t in terms if t and text_lower.find(t) != -1]
                if positions:
                    matched_entities.append((min(positions), ent))

            if len(matched_entities) < 2:
                continue

            matched_entities.sort(key=lambda pair: pair[0])

            # Check explicit predicate patterns between ordered entity pairs
            matched_pred: tuple[ScientificPredicate, float] | None = None
            for pattern, pred, conf in _PREDICATE_PATTERNS:
                if pattern.search(passage.passage_text):
                    matched_pred = (pred, conf)
                    break

            subj_ent = matched_entities[0][1]
            obj_ent = matched_entities[1][1]
            if subj_ent.entity_id == obj_ent.entity_id:
                continue

            if matched_pred:
                predicate, confidence = matched_pred
                status = VerificationStatus.EVIDENCE_SUPPORTED
            else:
                # Co-occurrence only remains a low-confidence candidate
                predicate = ScientificPredicate.ASSOCIATED_WITH
                confidence = 0.35
                status = VerificationStatus.CANDIDATE

            seed = f"{subj_ent.entity_id}|{predicate.value}|{obj_ent.entity_id}|{document_id}"
            assertion_id = "rel-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
            if assertion_id in seen_ids:
                continue
            seen_ids.add(assertion_id)

            assertions.append(
                RelationshipAssertion(
                    assertion_id=assertion_id,
                    subject_entity_id=subj_ent.entity_id,
                    predicate=predicate,
                    object_entity_id=obj_ent.entity_id,
                    research_id=research_id,
                    source_document_id=document_id,
                    evidence_ids=[passage.evidence_id],
                    source_page_numbers=[passage.page_number],
                    supporting_passages=[passage.passage_text],
                    extraction_method="rule_based",
                    confidence=confidence,
                    verification_status=status,
                )
            )

        return assertions
