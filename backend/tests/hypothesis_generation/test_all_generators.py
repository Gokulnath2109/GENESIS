import pytest

from app.hypothesis_generation.generators import (
    BoundaryConditionHypothesisGenerator,
    CausalHypothesisGenerator,
    ComparativeHypothesisGenerator,
    ContradictionBasedHypothesisGenerator,
    CorrelationalHypothesisGenerator,
    MechanisticHypothesisGenerator,
    MethodologicalHypothesisGenerator,
    PredictiveHypothesisGenerator,
)
from app.hypothesis_generation.schemas import HypothesisCategory, HypothesisContext


def _gap(cat: str, concepts: list[str]) -> dict:
    return {
        "gap_id": f"gap-{cat.lower()}",
        "title": f"Gap in {concepts[0]}",
        "description": f"Insufficient investigation of {concepts[0]} in target domain.",
        "category": cat,
        "scientific_concepts": concepts,
        "entity_ids": ["ent-1"],
        "paper_ids": ["doi:10.1000/test"],
        "document_ids": ["doc-1"],
        "supporting_evidence": [
            {
                "source_type": "document_claim",
                "document_id": "doc-1",
                "claim_id": "CLM1",
                "page_number": 1,
                "text_excerpt": "Supporting excerpt",
                "rationale": "Motivating evidence",
            }
        ],
        "contradictory_evidence": [],
        "validation_status": "PROPOSED",
    }


@pytest.mark.asyncio
async def test_all_eight_hypothesis_generators():
    ctx = HypothesisContext(
        research_question="How do dopants and sintering methods affect LLZO conductivity?",
        domain="Materials Science",
    )

    gaps = [
        _gap("EXPLICIT_RESEARCH_GAP", ["Ta5+ doping", "ionic conductivity"]),
        _gap("THEMATIC_GAP", ["LLZO", "Spark Plasma Sintering"]),
        _gap("METHODOLOGICAL_GAP", ["DFT", "EIS"]),
        _gap("POPULATION_CONTEXT_GAP", ["298 K", "LLZO"]),
        _gap("CONTRADICTION_GAP", ["Li7La3Zr2O12"]),
    ]

    generators = [
        (CausalHypothesisGenerator(), HypothesisCategory.CAUSAL),
        (CorrelationalHypothesisGenerator(), HypothesisCategory.CORRELATIONAL),
        (MechanisticHypothesisGenerator(), HypothesisCategory.MECHANISTIC),
        (ComparativeHypothesisGenerator(), HypothesisCategory.COMPARATIVE),
        (PredictiveHypothesisGenerator(), HypothesisCategory.PREDICTIVE),
        (MethodologicalHypothesisGenerator(), HypothesisCategory.METHODOLOGICAL),
        (BoundaryConditionHypothesisGenerator(), HypothesisCategory.BOUNDARY_CONDITION),
        (ContradictionBasedHypothesisGenerator(), HypothesisCategory.CONTRADICTION_BASED),
    ]

    for gen, expected_cat in generators:
        out = await gen.generate(ctx, gaps)
        assert len(out) >= 1, f"{gen.generator_name} produced no hypotheses"
        assert out[0].category == expected_cat
        assert len(out[0].falsification_criteria) >= 1
        assert len(out[0].supporting_evidence) >= 1
        if out[0].null_alternative is not None:
            assert out[0].null_alternative.null_hypothesis != out[0].null_alternative.alternative_hypothesis
