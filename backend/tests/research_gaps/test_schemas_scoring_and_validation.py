import pytest
from pydantic import ValidationError

from app.research_gaps.analyzers.base import RawGapCandidate
from app.research_gaps.exceptions import InvalidValidationTransitionError
from app.research_gaps.schemas import (
    AnalysisCorpusContext,
    EvidenceRole,
    GapCategory,
    GapEvidenceItem,
    GapValidationStatus,
    ResearchGapCandidate,
)
from app.research_gaps.services.evidence_analysis_service import EvidenceAnalysisService
from app.research_gaps.services.gap_scoring_service import GapScoringService
from app.research_gaps.services.gap_validation_service import GapValidationService


def test_schema_validation_rejects_invalid_category_and_score():
    with pytest.raises(ValidationError):
        GapEvidenceItem(
            source_type="document_claim",
            rationale="Missing role",
            role="invalid_role",  # type: ignore[arg-type]
        )

    with pytest.raises(ValidationError):
        ResearchGapCandidate.model_validate(
            {
                "gapId": "g1",
                "title": "Test",
                "description": "Desc",
                "category": "NOT_A_CATEGORY",
                "domain": "Physics",
                "detectionMethod": "test",
                "detectionRationale": "test",
                "confidenceScore": 150.0,
                "confidenceLevel": "HIGH",
                "importanceScore": 50.0,
                "noveltyEstimate": 50.0,
                "evidenceCoverageEstimate": 50.0,
                "scoreBreakdown": {},
            }
        )


def test_evidence_deduplication_and_scoring_determinism():
    ev_svc = EvidenceAnalysisService()
    scorer = GapScoringService(ev_svc)

    ev1 = GapEvidenceItem(
        source_type="document_claim",
        paper_id="doi:10.1000/a",
        document_id="doc-1",
        claim_id="C1",
        page_number=2,
        text_excerpt="Air sensitivity remains a limitation.",
        publication_year=2025,
        role=EvidenceRole.SUPPORTING,
        rationale="Author-stated limitation.",
    )
    ev_dup = ev1.model_copy()

    raw_single = RawGapCandidate(
        title="Air Sensitivity Limitation in LLZO",
        description="Authors noted air sensitivity.",
        category=GapCategory.EXPLICIT_RESEARCH_GAP,
        document_ids=["doc-1"],
        supporting_evidence=[ev1],
        detection_method="explicit_gap_analyzer",
        detection_rationale="Explicit limitation.",
        is_explicit=True,
    )
    raw_with_dup = raw_single.model_copy(update={"supporting_evidence": [ev1, ev_dup]})

    ctx = AnalysisCorpusContext(
        research_question="LLZO stability",
        domain="Materials Science",
        papers=[{"paper_id": "doi:10.1000/a", "publication_year": 2025}],
        extractions=[{"document_id": "doc-1"}],
    )

    s1 = scorer.score(raw_single, ctx)
    s2 = scorer.score(raw_with_dup, ctx)
    assert s1[0] == s2[0]  # Duplicate evidence must not inflate confidence
    assert 0.0 <= s1[0] <= 100.0
    assert s1[5].independent_source_count == 1

    # Missing provenance caps confidence at 25.0
    no_prov = RawGapCandidate(
        title="Unprovenanced Gap",
        description="No source IDs.",
        category=GapCategory.EVIDENCE_GAP,
        supporting_evidence=[],
        detection_method="test",
        detection_rationale="test",
    )
    s_no_prov = scorer.score(no_prov, ctx)
    assert s_no_prov[0] <= 25.0


def test_validation_state_transitions():
    validator = GapValidationService()
    validator.assert_valid_transition(GapValidationStatus.PROPOSED, GapValidationStatus.UNDER_REVIEW)
    validator.assert_valid_transition(GapValidationStatus.UNDER_REVIEW, GapValidationStatus.SUPPORTED)

    with pytest.raises(InvalidValidationTransitionError):
        validator.assert_valid_transition(GapValidationStatus.REJECTED, GapValidationStatus.SUPPORTED)
