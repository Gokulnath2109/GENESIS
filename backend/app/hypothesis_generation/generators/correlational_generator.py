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


class CorrelationalHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "correlational_generator"
    category = HypothesisCategory.CORRELATIONAL

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("THEMATIC_GAP", "EVIDENCE_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            var_a = concepts[0]
            var_b = concepts[1] if len(concepts) > 1 else "target property"
            sup, con = evidence_from_gap(gap)

            statement = (
                f"Within the investigated {context.domain} scope, variations in {var_a} "
                f"are systematically associated with variations in {var_b}."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Correlation Between {var_a} and {var_b}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"{var_a} <-> {var_b} (correlational)",
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name=var_a, role="independent"),
                        HypothesisVariable(name=var_b, role="dependent"),
                    ],
                    system_scope=f"{context.domain} observational and benchmark datasets",
                    null_alternative=NullAlternativePair(
                        null_hypothesis=f"No measurable correlation exists between {var_a} and {var_b}.",
                        alternative_hypothesis=statement,
                        variables=[var_a, var_b],
                        experimental_scope=context.domain,
                    ),
                    expected_observations=[f"Joint measurements of {var_a} and {var_b} exhibit non-zero covariance."],
                    falsification_criteria=[
                        f"Measured correlation between {var_a} and {var_b} is indistinguishable from zero across independent samples."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Proposes statistical association without asserting direct causation.",
                    assumptions=["Measurement scales for both variables are consistent across samples."],
                    alternative_explanations=["Correlation may be driven by an unmeasured third variable."],
                    limitations=["Correlational formulation does not establish causal direction."],
                    uncertainties=["Sample size and dataset selection bias may affect observed covariance."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
