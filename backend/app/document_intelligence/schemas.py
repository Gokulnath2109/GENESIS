from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.api import CamelModel


class BoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float
    page_number: int | None = None


class ScientificDocument(BaseModel):
    document_id: str
    research_id: str | None = None
    source_paper_id: str | None = None
    filename: str
    file_hash: str
    file_size_bytes: int
    mime_type: str
    page_count: int | None = None
    processing_status: Literal["uploaded", "processing", "processed", "failed"] = "uploaded"
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    uploaded_by: str | None = None
    error_message: str | None = None


class DocumentMetadata(BaseModel):
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    subject: str | None = None
    creation_date: str | None = None
    modification_date: str | None = None
    page_count: int = 0
    producer: str | None = None
    pdf_version: str | None = None
    source_paper_metadata: dict[str, Any] | None = None


class DocumentPage(BaseModel):
    page_number: int = Field(ge=1)
    extracted_text: str
    normalized_text: str
    extraction_method: str = "pdfplumber"
    ocr_candidate: bool = False
    warnings: list[str] = Field(default_factory=list)


class DocumentSection(BaseModel):
    section_id: str
    document_id: str
    heading: str
    normalized_section_type: str
    level: int = 1
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    content: str


class DocumentParagraph(BaseModel):
    paragraph_id: str
    section_id: str | None = None
    page_number: int = Field(ge=1)
    text: str
    character_start: int | None = None
    character_end: int | None = None


class ExtractedTable(BaseModel):
    table_id: str
    page_number: int = Field(ge=1)
    caption: str | None = None
    headers: list[str] = Field(default_factory=list)
    headers_inferred: bool = False
    rows: list[list[str]] = Field(default_factory=list)
    row_count: int = 0
    column_count: int = 0
    footnotes: list[str] = Field(default_factory=list)
    units: list[str] = Field(default_factory=list)
    bounding_box: BoundingBox | None = None
    extraction_status: Literal["complete", "partial", "uncertain"] = "complete"


class ExtractedFigure(BaseModel):
    figure_id: str
    document_id: str
    page_number: int = Field(ge=1)
    caption: str | None = None
    asset_reference: str | None = None
    bounding_box: BoundingBox | None = None
    extraction_method: str = "pdfplumber"
    warnings: list[str] = Field(default_factory=list)


class ExtractedEquation(BaseModel):
    equation_id: str
    page_number: int = Field(ge=1)
    raw_expression: str
    normalized_expression: str | None = None
    equation_number: str | None = None
    context_text: str | None = None
    bounding_box: BoundingBox | None = None
    extraction_status: Literal["extracted", "incomplete", "image_only"] = "extracted"


class ExtractedReference(BaseModel):
    reference_id: str
    raw_text: str
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    doi: str | None = None
    url: str | None = None
    page_number: int | None = None


class ScientificEntity(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    normalized_name: str | None = None
    source_document: str
    page_number: int = Field(ge=1)
    source_passage: str
    character_start: int | None = None
    character_end: int | None = None
    extraction_method: str = "rule_based"
    extraction_status: Literal["extracted", "inferred"] = "extracted"


class ScientificClaim(BaseModel):
    claim_id: str
    claim_text: str
    claim_type: Literal[
        "finding",
        "observation",
        "statistical_result",
        "methodology",
        "limitation",
        "conclusion",
        "negative_finding",
    ]
    document_id: str
    supporting_passage: str
    page_number: int = Field(ge=1)
    section_name: str | None = None
    character_start: int | None = None
    character_end: int | None = None
    extraction_method: str = "heuristic"
    validation_status: Literal["verified_quote", "unverified", "rejected"] = "verified_quote"


class DocumentExtractionResult(BaseModel):
    document_id: str
    research_id: str | None = None
    source_paper_id: str | None = None
    metadata: DocumentMetadata
    pages: list[DocumentPage] = Field(default_factory=list)
    sections: list[DocumentSection] = Field(default_factory=list)
    paragraphs: list[DocumentParagraph] = Field(default_factory=list)
    tables: list[ExtractedTable] = Field(default_factory=list)
    figures: list[ExtractedFigure] = Field(default_factory=list)
    equations: list[ExtractedEquation] = Field(default_factory=list)
    references: list[ExtractedReference] = Field(default_factory=list)
    entities: list[ScientificEntity] = Field(default_factory=list)
    claims: list[ScientificClaim] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    extractor_versions: dict[str, str] = Field(default_factory=dict)
    extraction_status: Literal["completed", "partial", "failed"] = "completed"
    processing_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ResearchDocumentResponse(CamelModel):
    """Module 01-compatible document summary response."""

    id: str
    project_id: str | None = None
    source_paper_id: str | None = None
    file_name: str
    file_type: str
    file_size_bytes: int
    file_hash: str
    status: str
    uploaded_at: datetime
    uploaded_by: str
    page_count: int | None = None
    error_message: str | None = None


class ProcessDocumentResponse(CamelModel):
    document_id: str
    status: str
    message: str
