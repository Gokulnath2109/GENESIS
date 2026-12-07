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


class MethodologicalHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "methodological_generator"
    category = HypothesisCategory.METHODOLOGICAL

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("METHODOLOGICAL_GAP", "REPRODUCIBILITY_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            method_name = concepts[0]
            sup, con = evidence_from_gap(gap)

            statement = (
                f"Pairing {method_name} with an independent experimental validation method "
                f"improves measurement reliability in {context.domain} investigations."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Methodological Triangulation for {method_name}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"Triangulation({method_name}, orthogonal_method) -> reliability",
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name="Validation methodology", role="independent"),
                        HypothesisVariable(name="Inter-study reproducibility", role="dependent"),
                    ],
                    system_scope=f"{context.domain} methodological evaluation",
                    null_alternative=NullAlternativePair(
                        null_hypothesis=f"Adding orthogonal validation to {method_name} yields no improvement in reproducibility.",
                        alternative_hypothesis=statement,
                        variables=[method_name, "inter-study reproducibility"],
                        experimental_scope=context.domain,
                    ),
                    expected_observations=["Orthogonal validation identifies systematic bias missed by single-method studies."],
                    falsification_criteria=[
                        f"Multi-method validation produces identical bias and variance profiles to {method_name} alone."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Addresses single-method concentration or unvalidated computational predictions.",
                    assumptions=["An orthogonal experimental or computational method is applicable."],
                    alternative_explanations=["Discrepancies may reflect sample degradation between measurements."],
                    limitations=["Assumed reliability gain requires empirical benchmarking."],
                    uncertainties=["Cost and throughput tradeoffs of orthogonal validation."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
