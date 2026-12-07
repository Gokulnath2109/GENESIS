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


class BoundaryConditionHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "boundary_condition_generator"
    category = HypothesisCategory.BOUNDARY_CONDITION

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("POPULATION_CONTEXT_GAP", "TEMPORAL_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            cond = concepts[0]
            sup, con = evidence_from_gap(gap)

            statement = (
                f"The primary {context.domain} relationship observed near {cond} weakens or "
                "changes direction outside that tested operating regime."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Boundary Condition Sensitivity Beyond {cond}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"Regime({cond}) moderates primary effect",
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name=cond, role="moderating", description="Operating regime boundary"),
                        HypothesisVariable(name="Primary measured property", role="dependent"),
                    ],
                    system_scope=f"{context.domain} multi-regime operating envelope",
                    boundary_conditions=[f"Observed regime: {cond}", "Extended regime outside initial corpus"],
                    expected_observations=[f"Slope or sign of measured response shifts outside {cond}."],
                    falsification_criteria=[
                        f"Measured relationship remains invariant across regimes well outside {cond}."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Motivated by narrow operating-condition or temporal coverage in corpus.",
                    assumptions=["System remains physically stable across extended operating conditions."],
                    alternative_explanations=["Observed regime differences may reflect measurement calibration drift."],
                    limitations=["Exact threshold where regime change occurs is unknown from current corpus."],
                    uncertainties=["Non-linear phase or kinetic transitions outside observed window."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
