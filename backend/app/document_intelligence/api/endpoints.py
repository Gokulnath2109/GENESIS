from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.db.models.entities import ResearchDocumentModel, UserModel
from app.db.session import get_db_session
from app.document_intelligence.intake.upload import (
    DocumentIntakeService,
    to_document_response,
)
from app.document_intelligence.schemas import (
    DocumentExtractionResult,
    DocumentPage,
    DocumentSection,
    ExtractedEquation,
    ExtractedFigure,
    ExtractedReference,
    ExtractedTable,
    ProcessDocumentResponse,
    ResearchDocumentResponse,
    ScientificClaim,
    ScientificEntity,
)
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
    get_document_intelligence_service,
)

router = APIRouter(tags=["Document Intelligence"])


def get_doc_service() -> DocumentIntelligenceService:
    return get_document_intelligence_service()


@router.get("/documents", response_model=list[ResearchDocumentResponse])
async def list_documents(
    project_id: str | None = None,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> list[ResearchDocumentResponse]:
    stmt = select(ResearchDocumentModel).order_by(ResearchDocumentModel.created_at.desc())
    if project_id:
        stmt = stmt.where(ResearchDocumentModel.project_id == project_id)
    rows = (await db.scalars(stmt)).all()
    return [to_document_response(r) for r in rows]


@router.post(
    "/documents/upload",
    response_model=ResearchDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    project_id: str | None = Form(default=None),
    source_paper_id: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db_session),
    user: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> ResearchDocumentResponse:
    content = await file.read()
    intake = DocumentIntakeService(storage=service.storage)
    row = await intake.intake_pdf(
        db,
        content=content,
        filename=file.filename,
        content_type=file.content_type,
        uploaded_by=user.full_name,
        project_id=project_id,
        source_paper_id=source_paper_id,
    )
    return to_document_response(row)


@router.get("/documents/{document_id}", response_model=ResearchDocumentResponse)
async def get_document_metadata(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ResearchDocumentResponse:
    row = await db.get(ResearchDocumentModel, document_id)
    if not row:
        raise NotFoundError(f"Document '{document_id}' not found.")
    return to_document_response(row)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> Response:
    row = await db.get(ResearchDocumentModel, document_id)
    if not row:
        raise NotFoundError(f"Document '{document_id}' not found.")
    service.storage.delete_document_artifacts(row.storage_key, row.extraction_key)
    await db.delete(row)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/documents/{document_id}/process",
    response_model=ProcessDocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def process_document_async(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> ProcessDocumentResponse:
    row = await db.get(ResearchDocumentModel, document_id)
    if not row:
        raise NotFoundError(f"Document '{document_id}' not found.")
    row.status = "processing"
    await db.commit()
    service.schedule_background_processing(document_id)
    return ProcessDocumentResponse(
        document_id=document_id,
        status="processing",
        message="Document intelligence pipeline scheduled.",
    )


@router.get("/documents/{document_id}/status", response_model=ProcessDocumentResponse)
async def get_document_status(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
) -> ProcessDocumentResponse:
    row = await db.get(ResearchDocumentModel, document_id)
    if not row:
        raise NotFoundError(f"Document '{document_id}' not found.")
    return ProcessDocumentResponse(
        document_id=row.id,
        status=row.status,
        message=row.error_message or f"Document status: {row.status}",
    )


@router.get("/documents/{document_id}/extraction", response_model=DocumentExtractionResult)
async def get_document_extraction(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> DocumentExtractionResult:
    return await service.get_extraction_result(db, document_id)


@router.get("/documents/{document_id}/pages", response_model=list[DocumentPage])
async def get_document_pages(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[DocumentPage]:
    return (await service.get_extraction_result(db, document_id)).pages


@router.get("/documents/{document_id}/sections", response_model=list[DocumentSection])
async def get_document_sections(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[DocumentSection]:
    return (await service.get_extraction_result(db, document_id)).sections


@router.get("/documents/{document_id}/tables", response_model=list[ExtractedTable])
async def get_document_tables(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[ExtractedTable]:
    return (await service.get_extraction_result(db, document_id)).tables


@router.get("/documents/{document_id}/figures", response_model=list[ExtractedFigure])
async def get_document_figures(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[ExtractedFigure]:
    return (await service.get_extraction_result(db, document_id)).figures


@router.get("/documents/{document_id}/equations", response_model=list[ExtractedEquation])
async def get_document_equations(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[ExtractedEquation]:
    return (await service.get_extraction_result(db, document_id)).equations


@router.get("/documents/{document_id}/references", response_model=list[ExtractedReference])
async def get_document_references(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[ExtractedReference]:
    return (await service.get_extraction_result(db, document_id)).references


@router.get("/documents/{document_id}/entities", response_model=list[ScientificEntity])
async def get_document_entities(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[ScientificEntity]:
    return (await service.get_extraction_result(db, document_id)).entities


@router.get("/documents/{document_id}/claims", response_model=list[ScientificClaim])
async def get_document_claims(
    document_id: str,
    db: AsyncSession = Depends(get_db_session),
    _: UserModel = Depends(get_current_user),
    service: DocumentIntelligenceService = Depends(get_doc_service),
) -> list[ScientificClaim]:
    return (await service.get_extraction_result(db, document_id)).claims
