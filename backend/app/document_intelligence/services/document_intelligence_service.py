import asyncio
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.db.models.entities import ResearchDocumentModel
from app.db.session import AsyncSessionLocal
from app.document_intelligence.config import get_document_config
from app.document_intelligence.extraction.equation_extractor import (
    extract_equations_from_pages,
)
from app.document_intelligence.extraction.figure_extractor import (
    extract_figures_from_pdf,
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
from app.document_intelligence.intake.storage import LocalDocumentStorage
from app.document_intelligence.intelligence.claim_extractor import (
    extract_scientific_claims,
)
from app.document_intelligence.intelligence.entity_extractor import (
    extract_scientific_entities,
)
from app.document_intelligence.intelligence.evidence_validator import (
    validate_claim_evidence,
)
from app.document_intelligence.schemas import DocumentExtractionResult

logger = get_logger("document_intelligence.service")


class DocumentIntelligenceService:
    """Orchestrates end-to-end scientific PDF parsing, extraction, and evidence validation."""

    def __init__(self, storage: LocalDocumentStorage | None = None) -> None:
        self.storage = storage or LocalDocumentStorage()
        cfg = get_document_config()
        self._semaphore = asyncio.Semaphore(cfg.max_concurrent_tasks)
        self._background_tasks: dict[str, asyncio.Task[None]] = {}

    async def process_document(
        self, db: AsyncSession, document_id: str
    ) -> DocumentExtractionResult:
        row = await db.get(ResearchDocumentModel, document_id)
        if not row:
            raise NotFoundError(f"Document '{document_id}' not found.")

        cfg = get_document_config()
        pdf_path = self.storage.get_pdf_path(row.storage_key)
        if not pdf_path.exists():
            row.status = "failed"
            row.error_message = "Stored PDF artifact could not be located."
            await db.commit()
            raise NotFoundError("Stored PDF artifact is missing.")

        row.status = "processing"
        row.error_message = None
        await db.commit()

        warnings: list[str] = []
        try:
            async with self._semaphore:
                result = await asyncio.wait_for(
                    asyncio.to_thread(self._run_sync_pipeline, row, str(pdf_path)),
                    timeout=cfg.processing_timeout,
                )

            extraction_key = self.storage.save_extraction_json(
                row.id, result.model_dump(mode="json")
            )
            row.extraction_key = extraction_key
            row.page_count = result.metadata.page_count
            row.status = "processed"
            await db.commit()
            return result

        except TimeoutError:
            row.status = "failed"
            row.error_message = "Document processing exceeded configured timeout."
            await db.commit()
            raise
        except Exception as exc:
            logger.exception("Document processing failed for %s: %s", document_id, exc)
            row.status = "failed"
            row.error_message = f"Processing failed: {exc}"
            warnings.append(str(exc))
            await db.commit()
            raise

    def _run_sync_pipeline(
        self, row: ResearchDocumentModel, pdf_path_str: str
    ) -> DocumentExtractionResult:
        from pathlib import Path

        pdf_path = Path(pdf_path_str)
        warnings: list[str] = []

        metadata, pages = extract_pdf_metadata_and_pages(pdf_path)
        for p in pages:
            warnings.extend(p.warnings)

        sections, paragraphs = extract_sections_and_paragraphs(row.id, pages)
        tables, table_warnings = extract_tables_from_pdf(pdf_path, pages)
        warnings.extend(table_warnings)

        figures, fig_warnings = extract_figures_from_pdf(
            row.id, pdf_path, pages, self.storage
        )
        warnings.extend(fig_warnings)

        equations = extract_equations_from_pages(pages)
        references = extract_references_from_sections(sections)
        entities = extract_scientific_entities(row.id, pages)
        raw_claims = extract_scientific_claims(row.id, pages, sections)
        claims = validate_claim_evidence(raw_claims, pages)

        has_any_text = any(p.normalized_text.strip() for p in pages)
        status: str = "completed"
        if not has_any_text:
            status = "partial"
            warnings.append(
                "No native text extracted; document may be scanned/image-only (OCR disabled or unavailable)."
            )
        elif warnings:
            status = "partial"

        return DocumentExtractionResult(
            document_id=row.id,
            research_id=row.project_id,
            source_paper_id=row.source_paper_id,
            metadata=metadata,
            pages=pages,
            sections=sections,
            paragraphs=paragraphs,
            tables=tables,
            figures=figures,
            equations=equations,
            references=references,
            entities=entities,
            claims=claims,
            warnings=list(dict.fromkeys(warnings)),
            extractor_versions={
                "module": "0.4.0",
                "pdf_parser": "pdfplumber+pypdf",
                "entity_extractor": "rule_based_v1",
                "claim_extractor": "heuristic_v1",
            },
            extraction_status=status,  # type: ignore[arg-type]
            processing_timestamp=datetime.now(UTC),
        )

    def schedule_background_processing(self, document_id: str) -> None:
        """Schedules non-blocking processing for HTTP 202 endpoints."""
        async def _runner() -> None:
            try:
                async with AsyncSessionLocal() as db:
                    await self.process_document(db, document_id)
            except Exception as exc:
                logger.warning("Background document processing failed for %s: %s", document_id, exc)
            finally:
                self._background_tasks.pop(document_id, None)

        task = asyncio.create_task(_runner())
        self._background_tasks[document_id] = task

    async def get_extraction_result(
        self, db: AsyncSession, document_id: str
    ) -> DocumentExtractionResult:
        row = await db.get(ResearchDocumentModel, document_id)
        if not row:
            raise NotFoundError(f"Document '{document_id}' not found.")
        if not row.extraction_key:
            raise NotFoundError(f"Document '{document_id}' has not been processed yet.")
        payload = self.storage.load_extraction_json(row.extraction_key)
        if not payload:
            raise NotFoundError("Extraction artifact not found in storage.")
        return DocumentExtractionResult.model_validate(payload)


_doc_service: DocumentIntelligenceService | None = None


def get_document_intelligence_service() -> DocumentIntelligenceService:
    global _doc_service
    if _doc_service is None:
        _doc_service = DocumentIntelligenceService()
    return _doc_service
