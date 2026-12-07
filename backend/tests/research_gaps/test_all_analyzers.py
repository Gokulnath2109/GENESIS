import pytest

from app.research_gaps.analyzers import (
    ContradictionGapAnalyzer,
    EvidenceGapAnalyzer,
    ExplicitGapAnalyzer,
    MethodologicalGapAnalyzer,
    PopulationContextGapAnalyzer,
    TemporalGapAnalyzer,
    ThematicGapAnalyzer,
)
from app.research_gaps.schemas import AnalysisCorpusContext, GapCategory


@pytest.mark.asyncio
async def test_explicit_gap_analyzer_extracts_limitations_and_skips_rejected():
    ctx = AnalysisCorpusContext(
        research_question="LLZO air stability",
        domain="Materials Science",
        keywords=["LLZO"],
        extractions=[
            {
                "document_id": "doc-1",
                "source_paper_id": "doi:10.1000/1",
                "claims": [
                    {
                        "claim_id": "C1",
                        "claim_type": "limitation",
                        "claim_text": "Air sensitivity remains a limitation for large-scale cell assembly.",
                        "supporting_passage": "Air sensitivity remains a limitation for large-scale cell assembly.",
                        "page_number": 2,
                        "section_name": "4. Limitations",
                        "validation_status": "verified_quote",
                    },
                    {
                        "claim_id": "C2",
                        "claim_type": "limitation",
                        "claim_text": "Rejected fabricated limitation.",
                        "validation_status": "rejected",
                    },
                ],
                "sections": [],
            }
        ],
    )
    res = await ExplicitGapAnalyzer().analyze(ctx)
    assert len(res) == 1
    assert res[0].category == GapCategory.EXPLICIT_RESEARCH_GAP
    assert res[0].is_explicit is True


@pytest.mark.asyncio
async def test_thematic_methodological_temporal_contradiction_context_and_evidence_analyzers():
    ctx = AnalysisCorpusContext(
        research_question="LLZO ionic conductivity",
        domain="Materials Science",
        keywords=["LLZO", "DFT"],
        papers=[
            {"paper_id": "p1", "title": "Early LLZO Study", "publication_year": 2012, "doi": "10.1/old"},
            {"paper_id": "p2", "title": "Undated Preprint"},
        ],
        extractions=[
            {
                "document_id": "doc-1",
                "claims": [
                    {
                        "claim_id": "C1",
                        "claim_type": "finding",
                        "claim_text": "LLZO achieved 1.14 mS/cm at 298 K.",
                        "page_number": 1,
                        "validation_status": "verified_quote",
                    }
                ],
            }
        ],
        entities=[
            {
                "entity_id": "e1",
                "canonical_name": "Li7La3Zr2O12",
                "entity_type": "ChemicalCompound",
                "source_document_ids": ["doc-1"],
            },
            {
                "entity_id": "e2",
                "canonical_name": "DFT",
                "entity_type": "ScientificMethod",
                "source_document_ids": ["doc-1"],
            },
        ],
        assertions=[
            {
                "assertion_id": "rel-1",
                "subject_entity_id": "e1",
                "object_entity_id": "e2",
                "predicate": "USES_METHOD",
                "verification_status": "evidence_supported",
                "evidence_ids": ["ev-1"],
                "source_document_id": "doc-1",
            }
        ],
        contradictions=[
            {
                "candidate_id": "contra-1",
                "entity_pair": ["Li7La3Zr2O12", "Li7La3Zr2O12"],
                "claim_a": {"claim_id": "C1", "document_id": "doc-1", "claim_text": "Improved conductivity.", "page_number": 1},
                "claim_b": {"claim_id": "C2", "document_id": "doc-2", "claim_text": "No improvement.", "page_number": 2},
                "explanation": "Opposing findings under different sintering temperatures.",
            }
        ],
    )

    # Methodological (computational DFT without experimental methods)
    meth = await MethodologicalGapAnalyzer().analyze(ctx)
    assert len(meth) == 1
    assert meth[0].category == GapCategory.METHODOLOGICAL_GAP

    # Temporal (2012 paper > 5 years old + warns about undated preprint)
    temp = await TemporalGapAnalyzer().analyze(ctx)
    assert len(temp) == 1
    assert temp[0].category == GapCategory.TEMPORAL_GAP
    assert len(temp[0].warnings) == 1

    # Contradiction
    contra = await ContradictionGapAnalyzer().analyze(ctx)
    assert len(contra) == 1
    assert contra[0].category == GapCategory.CONTRADICTION_GAP
    assert len(contra[0].contradictory_evidence) == 1

    # Population/Context (only 298 K observed)
    pop = await PopulationContextGapAnalyzer().analyze(ctx)
    assert len(pop) == 1
    assert pop[0].category == GapCategory.POPULATION_CONTEXT_GAP

    # Evidence & Reproducibility
    ev = await EvidenceGapAnalyzer().analyze(ctx)
    cats = {g.category for g in ev}
    assert GapCategory.REPRODUCIBILITY_GAP in cats
    assert GapCategory.EVIDENCE_GAP in cats

    # Thematic (add disconnected concept e3)
    ctx.entities.append(
        {
            "entity_id": "e3",
            "canonical_name": "Spark Plasma Sintering",
            "entity_type": "ScientificConcept",
            "source_document_ids": ["doc-1"],
        }
    )
    them = await ThematicGapAnalyzer().analyze(ctx)
    assert len(them) == 1
    assert them[0].category == GapCategory.THEMATIC_GAP
    assert them[0].is_explicit is False
