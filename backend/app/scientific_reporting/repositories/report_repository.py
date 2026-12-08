from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import ScientificReportModel
from app.scientific_reporting.exceptions import ReportNotFoundError
from app.scientific_reporting.schemas.enums import ReportCategory, ReportStatus
from app.scientific_reporting.schemas.report import ScientificReportRecord


class ReportRepository:
    """Async repository for versioned scientific reports and export metadata."""

    async def save_report(
        self,
        db: AsyncSession,
        record: ScientificReportRecord,
        owner_id: str | None = None,
    ) -> ScientificReportRecord:
        existing = await db.get(ScientificReportModel, record.report_id)
        payload = record.model_dump(mode="json")
        if existing is not None:
            existing.title = record.title[:300]
            existing.status = record.status.value
            existing.version = record.version
            existing.payload = payload
            await db.commit()
            await db.refresh(existing)
            return self._to_record(existing)

        row = ScientificReportModel(
            id=record.report_id,
            owner_id=owner_id,
            research_id=record.research_id,
            title=record.title[:300],
            category=record.category.value,
            domain=record.domain,
            status=record.status.value,
            version=record.version,
            payload=payload,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return self._to_record(row)

    async def get_report(
        self,
        db: AsyncSession,
        report_id: str,
        owner_id: str | None = None,
    ) -> ScientificReportRecord:
        row = await db.get(ScientificReportModel, report_id)
        if row is None:
            raise ReportNotFoundError(f"Scientific report '{report_id}' was not found.")
        if owner_id is not None and row.owner_id is not None and row.owner_id != owner_id:
            raise ReportNotFoundError(f"Scientific report '{report_id}' was not found.")
        return self._to_record(row)

    async def list_reports(
        self,
        db: AsyncSession,
        *,
        owner_id: str | None = None,
        category: ReportCategory | None = None,
        status: ReportStatus | None = None,
        domain: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ScientificReportRecord], int]:
        filters = []
        if owner_id:
            filters.append(ScientificReportModel.owner_id == owner_id)
        if category:
            filters.append(ScientificReportModel.category == category.value)
        if status:
            filters.append(ScientificReportModel.status == status.value)
        if domain:
            filters.append(ScientificReportModel.domain == domain)

        count_stmt = select(func.count(ScientificReportModel.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await db.execute(count_stmt)).scalar_one() or 0)

        stmt = select(ScientificReportModel)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(ScientificReportModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await db.execute(stmt)).scalars().all()
        return [self._to_record(r) for r in rows], total

    @staticmethod
    def _to_record(row: ScientificReportModel) -> ScientificReportRecord:
        rec = ScientificReportRecord.model_validate(row.payload)
        rec.created_at = row.created_at
        rec.updated_at = row.updated_at
        return rec
