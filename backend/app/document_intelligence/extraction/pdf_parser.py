from pathlib import Path
from typing import Any

import pdfplumber
from pypdf import PdfReader

from app.document_intelligence.extraction.reading_order import extract_reading_order_text
from app.document_intelligence.extraction.text_cleaner import (
    detect_repeated_headers_footers,
    normalize_scientific_text,
    strip_headers_footers,
)
from app.document_intelligence.schemas import DocumentMetadata, DocumentPage


def extract_pdf_metadata_and_pages(pdf_path: Path) -> tuple[DocumentMetadata, list[DocumentPage]]:
    """Extracts document-level metadata (pypdf) and one-based pages (pdfplumber)."""
    reader = PdfReader(str(pdf_path))
    raw_meta: dict[str, Any] = dict(reader.metadata or {})

    authors: list[str] = []
    raw_author = raw_meta.get("/Author")
    if raw_author:
        authors = [a.strip() for a in str(raw_author).replace(";", ",").split(",") if a.strip()]

    metadata = DocumentMetadata(
        title=str(raw_meta.get("/Title")).strip() if raw_meta.get("/Title") else None,
        authors=authors,
        subject=str(raw_meta.get("/Subject")).strip() if raw_meta.get("/Subject") else None,
        creation_date=str(raw_meta.get("/CreationDate")) if raw_meta.get("/CreationDate") else None,
        modification_date=str(raw_meta.get("/ModDate")) if raw_meta.get("/ModDate") else None,
        page_count=len(reader.pages),
        producer=str(raw_meta.get("/Producer")) if raw_meta.get("/Producer") else None,
        pdf_version=getattr(reader, "pdf_header", None),
    )

    raw_pages: list[tuple[int, str, str, list[str]]] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            warnings: list[str] = []
            try:
                raw_text, method = extract_reading_order_text(page)
            except Exception as exc:
                raw_text = ""
                method = "pdfplumber_error"
                warnings.append(f"Page {idx} extraction error: {exc}")
            raw_pages.append((idx, raw_text, method, warnings))

    repeated = detect_repeated_headers_footers([rp[1] for rp in raw_pages])

    pages: list[DocumentPage] = []
    for page_num, raw_text, method, warnings in raw_pages:
        cleaned_hf = strip_headers_footers(raw_text, repeated)
        normalized = normalize_scientific_text(cleaned_hf)
        ocr_candidate = len(normalized.strip()) < 40
        if ocr_candidate:
            warnings.append("Low or absent native text; page marked as OCR candidate.")
        pages.append(
            DocumentPage(
                page_number=page_num,
                extracted_text=raw_text,
                normalized_text=normalized,
                extraction_method=method,
                ocr_candidate=ocr_candidate,
                warnings=warnings,
            )
        )

    return metadata, pages
