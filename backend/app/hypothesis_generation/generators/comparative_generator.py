from app.hypothesis_generation.generators.base import (
    BaseHypothesisGenerator,
    RawHypothesisCandidate,
    evidence_from_gap,
)
from app.hypothesis_generation.schemas.hypothesis import (
    HypothesisCategory,
    HypothesisContext,
    HypothesisVariable,
    NullAlternativePair,
)


class ComparativeHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "comparative_generator"
    category = HypothesisCategory.COMPARATIVE

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("METHODOLOGICAL_GAP", "THEMATIC_GAP", "REPRODUCIBILITY_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            item_a = concepts[0]
            item_b = concepts[1] if len(concepts) > 1 else "baseline reference approach"
            sup, con = evidence_from_gap(gap)

            statement = (
                f"Under identical {context.domain} evaluation conditions, {item_a} yields "
                f"measurable performance differences compared with {item_b}."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Comparative Evaluation: {item_a} vs. {item_b}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"{item_a} vs {item_b}",
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name="Method / Material Choice", role="independent"),
                        HypothesisVariable(name="Benchmark Metric", role="dependent"),
                        HypothesisVariable(name="Identical test protocol", role="control"),
                    ],
                    system_scope=f"Controlled benchmark comparison in {context.domain}",
                    null_alternative=NullAlternativePair(
                        null_hypothesis=f"No measurable difference exists between {item_a} and {item_b} under identical conditions.",
                        alternative_hypothesis=statement,
                        variables=[item_a, item_b],
                        experimental_scope=context.domain,
                    ),
                    expected_observations=[f"Head-to-head benchmarking reveals systematic metric divergence between {item_a} and {item_b}."],
                    falsification_criteria=[
                        f"Head-to-head trials under identical protocols show equivalent performance between {item_a} and {item_b}."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Addresses missing head-to-head benchmark comparisons identified in gap analysis.",
                    assumptions=["Both candidates can be evaluated on a shared benchmark protocol."],
                    alternative_explanations=["Apparent differences may stem from inconsistent calibration or sample preparation."],
                    limitations=["Does not specify which candidate dominates across all operating regimes."],
                    uncertainties=["Benchmark metric selection may favor one candidate."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
