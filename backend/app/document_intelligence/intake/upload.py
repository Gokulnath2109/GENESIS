import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.models.entities import ResearchDocumentModel
from app.document_intelligence.config import get_document_config
from app.document_intelligence.intake.storage import LocalDocumentStorage
from app.document_intelligence.intake.validation import validate_pdf_bytes
from app.document_intelligence.schemas import ResearchDocumentResponse


def to_document_response(row: ResearchDocumentModel) -> ResearchDocumentResponse:
    return ResearchDocumentResponse(
        id=row.id,
        project_id=row.project_id,
        source_paper_id=row.source_paper_id,
        file_name=row.file_name,
        file_type=row.file_type,
        file_size_bytes=row.file_size_bytes,
        file_hash=row.file_hash,
        status=row.status,
        uploaded_at=row.created_at,
        uploaded_by=row.uploaded_by,
        page_count=row.page_count,
        error_message=row.error_message,
    )


class DocumentIntakeService:
    """Validates, deduplicates, stores, and registers uploaded scientific PDFs."""

    def __init__(self, storage: LocalDocumentStorage | None = None) -> None:
        self.storage = storage or LocalDocumentStorage()

    async def intake_pdf(
        self,
        db: AsyncSession,
        *,
        content: bytes,
        filename: str | None,
        content_type: str | None,
        uploaded_by: str,
        project_id: str | None = None,
        source_paper_id: str | None = None,
    ) -> ResearchDocumentModel:
        cfg = get_document_config()
        safe_name, page_count, sha256_hash = validate_pdf_bytes(
            content=content,
            filename=filename,
            content_type=content_type,
            max_upload_bytes=cfg.max_upload_bytes,
            max_pages=cfg.max_pages,
        )

        # Duplicate detection by SHA-256 within same project scope
        dup_query = select(ResearchDocumentModel).where(
            ResearchDocumentModel.file_hash == sha256_hash
        )
        if project_id:
            dup_query = dup_query.where(ResearchDocumentModel.project_id == project_id)
        existing = await db.scalar(dup_query)
        if existing:
            raise ConflictError(
                f"Duplicate PDF detected (SHA-256 matches existing document '{existing.id}')."
            )

        doc_id = str(uuid.uuid4())
        storage_key = self.storage.save_pdf(doc_id, content)

        row = ResearchDocumentModel(
            id=doc_id,
            project_id=project_id,
            source_paper_id=source_paper_id,
            uploaded_by=uploaded_by,
            file_name=safe_name,
            file_type=content_type or "application/pdf",
            file_size_bytes=len(content),
            file_hash=sha256_hash,
            storage_key=storage_key,
            page_count=page_count,
            status="uploaded",
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return row
