from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.exceptions import GenesisError
from app.db.models.entities import UserModel
from app.scientific_reporting.config import get_reporting_config
from app.scientific_reporting.exceptions import (
    ExportNotFoundError,
    ReportNotFoundError,
    ReportSectionNotFoundError,
)
from app.scientific_reporting.repositories.report_repository import ReportRepository
from app.scientific_reporting.schemas import (
    ExportRecord,
    ExportReportRequest,
    GenerateReportRequest,
    ReportCategory,
    ReportListResponse,
    ReportStatus,
    ReportVersionsResponse,
    ReviewReportRequest,
    ScientificReportRecord,
    UpdateSectionRequest,
    VersionCompareResponse,
)
from app.scientific_reporting.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Scientific Reporting"])

_service = ReportService()
_repo = ReportRepository()


def _raise_http(exc: Exception) -> None:
    if isinstance(exc, (ReportNotFoundError, ReportSectionNotFoundError, ExportNotFoundError)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, GenesisError):
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/generate",
    response_model=ScientificReportRecord,
    status_code=status.HTTP_201_CREATED,
)
async def generate_report(
    payload: GenerateReportRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReportRecord:
    try:
        report = await _service.generate_report(db, payload, owner_id=current_user.id)
        return await _repo.save_report(db, report, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("", response_model=ReportListResponse)
async def list_reports(
    category: ReportCategory | None = Query(default=None),
    report_status: ReportStatus | None = Query(default=None, alias="status"),
    domain: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ReportListResponse:
    reports, total = await _repo.list_reports(
        db,
        owner_id=current_user.id,
        category=category,
        status=report_status,
        domain=domain,
        page=page,
        page_size=page_size,
    )
    return ReportListResponse(
        total=total,
        page=page,
        page_size=page_size,
        reports=reports,
    )


@router.get("/{report_id}", response_model=ScientificReportRecord)
async def get_report(
    report_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReportRecord:
    try:
        return await _repo.get_report(db, report_id, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.patch("/{report_id}/sections/{section_id}", response_model=ScientificReportRecord)
async def update_draft_section(
    report_id: str,
    section_id: str,
    payload: UpdateSectionRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReportRecord:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        updated = _service.update_section(
            report, section_id, payload, updated_by=current_user.email
        )
        return await _repo.save_report(db, updated, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/{report_id}/validate", response_model=ScientificReportRecord)
async def validate_report(
    report_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReportRecord:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        validated = _service.validate_report(report)
        return await _repo.save_report(db, validated, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.post("/{report_id}/export", response_model=ExportRecord, status_code=status.HTTP_201_CREATED)
async def export_report(
    report_id: str,
    payload: ExportReportRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ExportRecord:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        updated, export_rec = _service.export_report(
            report, payload.format, filename_prefix=payload.filename_prefix
        )
        await _repo.save_report(db, updated, owner_id=current_user.id)
        return export_rec
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{report_id}/exports/{export_id}")
async def download_export(
    report_id: str,
    export_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> Response:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        export_rec = next((e for e in report.exports if e.export_id == export_id), None)
        if export_rec is None:
            raise ExportNotFoundError(f"Export '{export_id}' not found for report '{report_id}'.")
        safe_key = Path(export_rec.storage_key).name
        file_path = Path(get_reporting_config().storage_dir) / "exports" / safe_key
        if not file_path.exists():
            raise ExportNotFoundError("Export file is missing from storage.")
        return Response(
            content=file_path.read_bytes(),
            media_type=export_rec.mime_type,
            headers={"Content-Disposition": f'attachment; filename="{export_rec.filename}"'},
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{report_id}/versions", response_model=ReportVersionsResponse)
async def get_report_versions(
    report_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ReportVersionsResponse:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        return ReportVersionsResponse(
            report_id=report.report_id,
            current_version=report.version,
            versions=report.version_history,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.get("/{report_id}/versions/compare", response_model=VersionCompareResponse)
async def compare_report_versions(
    report_id: str,
    version_a: int = Query(default=1, ge=1),
    version_b: int = Query(default=2, ge=1),
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> VersionCompareResponse:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        va = next((v for v in report.version_history if v.version == version_a), None)
        vb = next((v for v in report.version_history if v.version == version_b), None)
        diffs: list[str] = []
        if va:
            diffs.append(f"v{va.version}: {va.change_summary}")
        if vb:
            diffs.append(f"v{vb.version}: {vb.change_summary}")
        return VersionCompareResponse(
            report_id=report.report_id,
            version_a=version_a,
            version_b=version_b,
            differences=diffs,
        )
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover


@router.patch("/{report_id}/review", response_model=ScientificReportRecord)
async def review_report(
    report_id: str,
    payload: ReviewReportRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: UserModel = Depends(get_current_user),
) -> ScientificReportRecord:
    try:
        report = await _repo.get_report(db, report_id, owner_id=current_user.id)
        reviewed = _service.review_report(report, payload, reviewer_id=current_user.email)
        return await _repo.save_report(db, reviewed, owner_id=current_user.id)
    except Exception as exc:
        _raise_http(exc)
        raise  # pragma: no cover
