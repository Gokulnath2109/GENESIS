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


class MechanisticHypothesisGenerator(BaseHypothesisGenerator):
    generator_name = "mechanistic_generator"
    category = HypothesisCategory.MECHANISTIC

    async def generate(
        self, context: HypothesisContext, suitable_gaps: list[dict]
    ) -> list[RawHypothesisCandidate]:
        candidates: list[RawHypothesisCandidate] = []
        for gap in suitable_gaps:
            if gap.get("category") not in ("EXPLICIT_RESEARCH_GAP", "CONTRADICTION_GAP", "THEMATIC_GAP"):
                continue
            concepts = gap.get("scientific_concepts") or [context.domain]
            target = concepts[0]
            sup, con = evidence_from_gap(gap)

            statement = (
                f"A mediating physical or chemical mechanism involving {target} explains the "
                f"observed behavior reported in '{gap.get('title')}'."
            )
            candidates.append(
                RawHypothesisCandidate(
                    title=f"Proposed Mechanism Involving {target}",
                    statement=statement,
                    category=self.category,
                    source_gap_ids=[str(gap["gap_id"])],
                    problem_description=str(gap.get("description") or ""),
                    scientific_concepts=concepts,
                    entity_ids=list(gap.get("entity_ids") or []),
                    paper_ids=list(gap.get("paper_ids") or []),
                    document_ids=list(gap.get("document_ids") or []),
                    proposed_relationship=f"Mechanism({target}) -> observed outcome",
                    proposed_mechanism=(
                        f"[Speculative] Intermediate state transitions mediated by {target} under {context.domain} conditions."
                    ),
                    mechanism_is_speculative=True,
                    variables=[
                        HypothesisVariable(name=target, role="mediating", description="Proposed mechanistic mediator"),
                        HypothesisVariable(name="Measured system response", role="dependent"),
                    ],
                    system_scope=context.domain,
                    expected_observations=[
                        f"Direct characterization of {target} intermediate states correlates with outcome shifts."
                    ],
                    falsification_criteria=[
                        f"Blocking or removing the {target} pathway fails to alter the observed outcome."
                    ],
                    supporting_evidence=sup,
                    contradictory_evidence=con,
                    mechanistic_rationale="Proposed mechanism explicitly marked speculative pending direct intermediate evidence.",
                    assumptions=["Intermediate states are observable with available characterization tools."],
                    alternative_explanations=["Competing surface or kinetic pathways may produce similar macroscopic observations."],
                    limitations=["Intermediate steps are not yet directly observed in the corpus."],
                    uncertainties=["Alternative competing mechanisms remain plausible."],
                )
            )
            if len(candidates) >= 2:
                break
        return candidates
