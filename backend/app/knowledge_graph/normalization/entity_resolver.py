from difflib import SequenceMatcher

from app.knowledge_graph.schemas import GraphEntityNode


class EntityResolutionService:
    """
    Conservative entity resolution:
      1. External ID match (same type)
      2. Exact normalized search name + matching entity type
      3. Known alias match + matching entity type
    Never auto-merges different entity types or fuzzy-similar distinct terms.
    """

    def resolve(
        self,
        incoming: GraphEntityNode,
        existing_entities: list[GraphEntityNode],
    ) -> tuple[GraphEntityNode, str | None]:
        """Returns (resolved_entity, match_explanation_or_none)."""
        for existing in existing_entities:
            if existing.entity_type != incoming.entity_type:
                continue

            # 1. External ID match
            if incoming.external_ids and existing.external_ids:
                for k, v in incoming.external_ids.items():
                    if existing.external_ids.get(k) == v:
                        return (
                            existing.model_copy(
                                update={"entity_id": existing.entity_id}
                            ),
                            f"Matched by external identifier {k}={v}",
                        )

            # 2. Exact normalized name
            if existing.normalized_search_name == incoming.normalized_search_name:
                return existing, "Matched by exact normalized name and entity type"

            # 3. Alias match
            existing_aliases = {a.lower() for a in existing.aliases}
            if incoming.normalized_search_name in existing_aliases or incoming.original_name.lower() in existing_aliases:
                return existing, "Matched by registered scientific alias"

        return incoming, None

    def find_fuzzy_candidates(
        self,
        entities: list[GraphEntityNode],
        *,
        threshold: float = 0.88,
    ) -> list[tuple[GraphEntityNode, GraphEntityNode, float]]:
        """Identifies candidate duplicate pairs for human review without auto-merging."""
        candidates: list[tuple[GraphEntityNode, GraphEntityNode, float]] = []
        for i, a in enumerate(entities):
            for b in entities[i + 1 :]:
                if a.entity_type != b.entity_type:
                    continue
                ratio = SequenceMatcher(
                    None, a.normalized_search_name, b.normalized_search_name
                ).ratio()
                if threshold <= ratio < 1.0:
                    candidates.append((a, b, round(ratio, 3)))
        return candidates
