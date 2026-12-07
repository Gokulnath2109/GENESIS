from pathlib import Path

import pytest

from app.document_intelligence.exceptions import (
    CorruptedDocumentError,
    DocumentTooLargeError,
    EncryptedDocumentError,
    InvalidDocumentError,
    PageLimitExceededError,
)
from app.document_intelligence.extraction.equation_extractor import (
    extract_equations_from_pages,
)
from app.document_intelligence.extraction.pdf_parser import (
    extract_pdf_metadata_and_pages,
)
from app.document_intelligence.extraction.reference_extractor import (
    extract_references_from_sections,
)
from app.document_intelligence.extraction.section_extractor import (
    extract_sections_and_paragraphs,
)
from app.document_intelligence.extraction.table_extractor import extract_tables_from_pdf
from app.document_intelligence.intake.validation import validate_pdf_bytes
from app.document_intelligence.intelligence.claim_extractor import (
    extract_scientific_claims,
)
from app.document_intelligence.intelligence.entity_extractor import (
    extract_scientific_entities,
)
from app.document_intelligence.intelligence.evidence_validator import (
    validate_claim_evidence,
)
from app.document_intelligence.schemas import ScientificClaim
from tests.document_intelligence.pdf_fixtures import (
    build_blank_pdf,
    build_encrypted_pdf,
    build_synthetic_scientific_pdf,
    build_two_column_pdf,
)


def test_pdf_intake_validation_guards():
    valid_pdf = build_synthetic_scientific_pdf()
    name, pages, sha = validate_pdf_bytes(
        content=valid_pdf,
        filename="../../unsafe/paper.pdf",
        content_type="application/pdf",
        max_upload_bytes=10 * 1024 * 1024,
        max_pages=50,
    )
    assert name == "paper.pdf"
    assert pages == 2
    assert len(sha) == 64

    with pytest.raises(InvalidDocumentError):
        validate_pdf_bytes(
            content=valid_pdf,
            filename="script.exe",
            content_type="application/pdf",
            max_upload_bytes=10_000_000,
            max_pages=50,
        )

    with pytest.raises(InvalidDocumentError):
        validate_pdf_bytes(
            content=b"not a pdf",
            filename="fake.pdf",
            content_type="application/pdf",
            max_upload_bytes=10_000_000,
            max_pages=50,
        )

    with pytest.raises(DocumentTooLargeError):
        validate_pdf_bytes(
            content=valid_pdf,
            filename="big.pdf",
            content_type="application/pdf",
            max_upload_bytes=100,
            max_pages=50,
        )

    with pytest.raises(PageLimitExceededError):
        validate_pdf_bytes(
            content=valid_pdf,
            filename="many.pdf",
            content_type="application/pdf",
            max_upload_bytes=10_000_000,
            max_pages=1,
        )

    with pytest.raises(EncryptedDocumentError):
        validate_pdf_bytes(
            content=build_encrypted_pdf(),
            filename="locked.pdf",
            content_type="application/pdf",
            max_upload_bytes=10_000_000,
            max_pages=50,
        )

    with pytest.raises(CorruptedDocumentError):
        validate_pdf_bytes(
            content=b"%PDF-1.7\ncorrupted-bytes",
            filename="broken.pdf",
            content_type="application/pdf",
            max_upload_bytes=10_000_000,
            max_pages=50,
        )


def test_full_pdf_extraction_structure_tables_entities_and_evidence(tmp_path: Path):
    pdf_path = tmp_path / "synthetic.pdf"
    pdf_path.write_bytes(build_synthetic_scientific_pdf())

    metadata, pages = extract_pdf_metadata_and_pages(pdf_path)
    assert metadata.title == "Garnet Electrolyte Conductivity Study"
    assert metadata.page_count == 2
    assert pages[0].page_number == 1
    assert pages[1].page_number == 2

    sections, paragraphs = extract_sections_and_paragraphs("doc-1", pages)
    sec_types = {s.normalized_section_type for s in sections}
    assert "abstract" in sec_types
    assert "methodology" in sec_types
    assert "results" in sec_types
    assert "references" in sec_types
    assert len(paragraphs) > 0

    tables, _ = extract_tables_from_pdf(pdf_path, pages)
    assert len(tables) == 1
    assert tables[0].headers == ["Composition", "Conductivity (mS/cm)", "Notes"]
    assert tables[0].rows[1][2] == ""  # Empty cell preserved

    equations = extract_equations_from_pages(pages)
    assert len(equations) >= 1
    assert equations[0].equation_number == "1"

    references = extract_references_from_sections(sections)
    assert len(references) == 1
    assert references[0].doi == "10.1002/anie.200701144"

    entities = extract_scientific_entities("doc-1", pages)
    entity_names = {e.entity_name for e in entities}
    assert "Li7La3Zr2O12" in entity_names
    assert "DFT" in entity_names

    claims = extract_scientific_claims("doc-1", pages, sections)
    assert len(claims) >= 2
    assert all(c.validation_status == "verified_quote" for c in claims)

    # Unsupported quotation must be rejected
    fake_claim = ScientificClaim(
        claim_id="CLM-FAKE",
        claim_text="Fabricated claim",
        claim_type="finding",
        document_id="doc-1",
        supporting_passage="This quote does not exist anywhere in the paper.",
        page_number=1,
    )
    checked = validate_claim_evidence([fake_claim], pages)
    assert checked[0].validation_status == "rejected"


def test_two_column_reading_order_and_blank_ocr_candidate(tmp_path: Path):
    two_col_path = tmp_path / "twocol.pdf"
    two_col_path.write_bytes(build_two_column_pdf())
    _, pages = extract_pdf_metadata_and_pages(two_col_path)
    assert pages[0].extraction_method == "pdfplumber_two_column"
    left_pos = pages[0].normalized_text.find("Left column line 10")
    right_pos = pages[0].normalized_text.find("Right column line 1")
    assert left_pos != -1 and right_pos != -1 and left_pos < right_pos

    blank_path = tmp_path / "blank.pdf"
    blank_path.write_bytes(build_blank_pdf())
    _, blank_pages = extract_pdf_metadata_and_pages(blank_path)
    assert blank_pages[0].ocr_candidate is True
