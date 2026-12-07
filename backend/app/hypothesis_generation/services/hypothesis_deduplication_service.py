from difflib import SequenceMatcher

from app.hypothesis_generation.config import get_hypothesis_config
from app.hypothesis_generation.generators.base import RawHypothesisCandidate


class HypothesisDeduplicationService:
    """
    Conservative hypothesis deduplication.
    Never merges candidates that differ in category, variables, or boundary conditions.
    """

    def deduplicate(
        self, candidates: list[RawHypothesisCandidate]
    ) -> list[RawHypothesisCandidate]:
        threshold = get_hypothesis_config().similarity_threshold
        unique: list[RawHypothesisCandidate] = []

        for cand in candidates:
            is_dup = False
            cand_vars = sorted(v.name.lower() for v in cand.variables)
            cand_bounds = sorted(b.lower() for b in cand.boundary_conditions)
            cand_stmt = " ".join(cand.statement.lower().split())

            for existing in unique:
                if existing.category != cand.category:
                    continue
                ex_vars = sorted(v.name.lower() for v in existing.variables)
                ex_bounds = sorted(b.lower() for b in existing.boundary_conditions)
                if cand_vars != ex_vars or cand_bounds != ex_bounds:
                    continue

                ex_stmt = " ".join(existing.statement.lower().split())
                if SequenceMatcher(None, cand_stmt, ex_stmt).ratio() >= threshold:
                    is_dup = True
                    break

            if not is_dup:
                unique.append(cand)

        return unique
