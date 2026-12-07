from app.hypothesis_generation.generators.base import (
    BaseHypothesisGenerator,
    RawHypothesisCandidate,
    evidence_from_gap,
)
from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisContext,
    HypothesisVariable,
)


class ContradictionBasedHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "contradiction_based_generator"
    category = HypothesisCategory.CONTRADICTION_BASED

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") != "CONTRADICTION_GAP":
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            target = concepts[0]
            sup, con = evidence_from_gap(gap)

            statement = (
                f"Conflicting findings reported for {target} arise from differences in "
                "experimental conditions, sample preparation, or measurement protocols across studies."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Reconciling Conflicting Findings on {target}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"Condition/Protocol differences moderate {target} outcomes",
                    proposed_mechanism=(
                        f"[Speculative] Hidden protocol or sample-state differences alter {target} behavior."
                    ),
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name="Experimental protocol / sample state", role="moderating"),
                        HypothesisVariable(name=f"{target} outcome", role="dependent"),
                    ],
                    system_scope=f"Cross-study reconciliation in {context.domain}",
                    expected_observations=[
                        f"Harmonizing sample preparation and measurement conditions eliminates the {target} discrepancy."
                    ],
                    falsification_criteria=[
                        f"Conflicting {target} outcomes persist even when protocols and sample states are strictly harmonized."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Derived directly from competing claims flagged in Module 05/06.",
                    assumptions=["Both conflicting studies accurately reported their respective measurements."],
                    alternative_explanations=["One study may contain an unreported systematic measurement artifact."],
                    limitations=["Cannot determine which protocol dominates without controlled replication."],
                    uncertainties=["Unreported synthesis or environmental parameters in primary papers."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
