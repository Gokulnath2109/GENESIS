import hashlib

from app.knowledge_graph.schemas import ContradictionCandidate
from app.knowledge_graph.storage.base import GraphStore


class ContradictionCandidateService:
    """
    Identifies candidate scientific conflicts across extracted claims while
    preserving both claims and requiring human or Module 06 review.
    """

    def __init__(self, store: GraphStore) -> None:
        self.store = store

    async def find_candidates(
        self, research_id: str | None = None
    ) -> list[ContradictionCandidate]:
        claims = await self.store.list_claims(research_id=research_id)
        entities = await self.store.search_entities(research_id=research_id, limit=200)
        entity_names = [e.canonical_name.lower() for e in entities]

        candidates: list[ContradictionCandidate] = []
        for i, ca in enumerate(claims):
            if ca.validation_status == "rejected":
                continue
            for cb in claims[i + 1 :]:
                if cb.validation_status == "rejected":
                    continue
                if ca.document_id == cb.document_id and ca.claim_id == cb.claim_id:
                    continue

                is_opposing_type = (
                    (ca.claim_type == "finding" and cb.claim_type == "negative_finding")
                    or (ca.claim_type == "negative_finding" and cb.claim_type == "finding")
                )
                if not is_opposing_type:
                    continue

                a_lower = ca.claim_text.lower()
                b_lower = cb.claim_text.lower()
                shared = [name for name in entity_names if name in a_lower and name in b_lower]
                if not shared:
                    continue

                seed = f"{ca.claim_id}|{cb.claim_id}"
                cid = "contra-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]
                candidates.append(
                    ContradictionCandidate(
                        candidate_id=cid,
                        entity_pair=(shared[0], shared[0]),
                        claim_a=ca,
                        claim_b=cb,
                        explanation=(
                            f"Opposing claim types ('{ca.claim_type}' vs '{cb.claim_type}') "
                            f"referencing '{shared[0]}'. Verify experimental conditions before concluding conflict."
                        ),
                        requires_human_review=True,
                    )
                )

        return candidates
