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


class PredictiveHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "predictive_generator"
    category = HypothesisCategory.PREDICTIVE

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("EXPLICIT_RESEARCH_GAP", "EVIDENCE_GAP", "TEMPORAL_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            predictor = concepts[0]
            sup, con = evidence_from_gap(gap)

            statement = (
                f"When {predictor} parameters are explicitly constrained in {context.domain} studies, "
                "measurable outcome variance across independent replicates will decrease."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Predictive Outcome for {predictor} Constraints",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"Constrained({predictor}) -> reduced outcome variance",
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name=predictor, role="independent"),
                        HypothesisVariable(name="Outcome variance across replicates", role="dependent"),
                    ],
                    system_scope=context.domain,
                    expected_observations=["Cross-study variance decreases when input parameters are standardized."],
                    expected_direction="decreased_variance",
                    applicable_conditions=["Independent multi-sample replication"],
                    falsification_criteria=[
                        "Standardizing predictor constraints fails to reduce variance relative to unconstrained trials."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Predicts measurable reproducibility improvement without fabricating numerical thresholds.",
                    assumptions=["Predictor parameters can be reliably measured and reported."],
                    alternative_explanations=["Variance may be dominated by stochastic instrumentation noise."],
                    limitations=["Exact numerical magnitude of variance reduction is not predicted without calibration data."],
                    uncertainties=["Corpus lacks multi-lab variance benchmarks."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
