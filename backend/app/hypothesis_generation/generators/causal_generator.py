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


class CausalHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "causal_generator"
    category = HypothesisCategory.CAUSAL

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("EXPLICIT_RESEARCH_GAP", "THEMATIC_GAP", "POPULATION_CONTEXT_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            cause = concepts[0]
            effect = concepts[1] if len(concepts) > 1 else f"measured {context.domain} performance"
            sup, con = evidence_from_gap(gap)

            statement = (
                f"Under controlled {context.domain} conditions, modulating {cause} "
                f"causes a measurable change in {effect}."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Causal Effect of {cause} on {effect}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"{cause} -> {effect}",
                    proposed_mechanism=(
                        f"Speculative causal pathway linking {cause} modulation to {effect} response."
                    ),
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name=cause, role="independent", description="Manipulated factor"),
                        HypothesisVariable(name=effect, role="dependent", description="Measured outcome"),
                        HypothesisVariable(name="Ambient/processing conditions", role="control"),
                        HypothesisVariable(name="Unmeasured sample heterogeneity", role="confounding"),
                    ],
                    system_scope=f"{context.domain} systems addressing: {context.research_question}",
                    boundary_conditions=[context.constraints] if context.constraints else ["Standard laboratory controls"],
                    null_alternative=NullAlternativePair(
                        null_hypothesis=f"Modulating {cause} produces no measurable change in {effect} under controlled conditions.",
                        alternative_hypothesis=statement,
                        variables=[cause, effect],
                        experimental_scope=context.domain,
                    ),
                    expected_observations=[f"Controlled variation in {cause} yields reproducible shifts in {effect}."],
                    expected_direction="directional_change_under_control",
                    applicable_conditions=["Controlled confounding variables"],
                    falsification_criteria=[
                        f"No statistically distinguishable shift in {effect} when {cause} is varied across controlled trials.",
                        "Observed effect disappears when confounding variables are controlled.",
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale=f"Motivated by gap '{gap.get('title')}' with traceable corpus evidence.",
                    assumptions=["Confounding variables can be held constant during investigation."],
                    alternative_explanations=[
                        "Observed association may arise from a shared latent variable rather than direct causation."
                    ],
                    limitations=["Causal direction is proposed, not yet experimentally established."],
                    uncertainties=["Corpus may omit boundary regimes where causal effect reverses."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
