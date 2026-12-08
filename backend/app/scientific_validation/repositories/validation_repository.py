from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import ScientificValidationModel
from app.scientific_validation.exceptions import ValidationNotFoundError
from app.scientific_validation.schemas.enums import (
    OverallRecommendation,
    ValidationRunStatus,
    ValidationTargetType,
)
from app.scientific_validation.schemas.validation import ValidationRunRecord


class ValidationRepository:
    """Async repository for immutable-versioned scientific validation runs."""

    async def save_run(
        self,
        db: AsyncSession,
        record: ValidationRunRecord,
        owner_id: str | None = None,
    ) -> ValidationRunRecord:
        existing = await db.get(ScientificValidationModel, record.validation_id)
        payload = record.model_dump(mode="json")
        rec_val = (
            record.assessment.overall_recommendation.value
            if record.assessment is not None
            else None
        )
        if existing is not None:
            existing.status = record.status.value
            existing.recommendation = rec_val
            existing.human_review_status = record.human_review.status.value
            existing.superseded_by = record.superseded_by
            existing.payload = payload
            await db.commit()
            await db.refresh(existing)
            return self._to_record(existing)

        row = ScientificValidationModel(
            id=record.validation_id,
            owner_id=owner_id,
            research_id=record.research_id,
            target_type=record.target_type.value,
            target_id=record.target_id,
            status=record.status.value,
            recommendation=rec_val,
            human_review_status=record.human_review.status.value,
            version=record.version,
            previous_validation_id=record.previous_validation_id,
            superseded_by=record.superseded_by,
            payload=payload,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return self._to_record(row)

    async def get_run(
        self,
        db: AsyncSession,
        validation_id: str,
        owner_id: str | None = None,
    ) -> ValidationRunRecord:
        row = await db.get(ScientificValidationModel, validation_id)
        if row is None:
            raise ValidationNotFoundError(f"Validation run '{validation_id}' was not found.")
        if owner_id is not None and row.owner_id is not None and row.owner_id != owner_id:
            raise ValidationNotFoundError(f"Validation run '{validation_id}' was not found.")
        return self._to_record(row)

    async def list_runs(
        self,
        db: AsyncSession,
        *,
        owner_id: str | None = None,
        target_type: ValidationTargetType | None = None,
        target_id: str | None = None,
        status: ValidationRunStatus | None = None,
        recommendation: OverallRecommendation | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ValidationRunRecord], int]:
        filters = []
        if owner_id:
            filters.append(ScientificValidationModel.owner_id == owner_id)
        if target_type:
            filters.append(ScientificValidationModel.target_type == target_type.value)
        if target_id:
            filters.append(ScientificValidationModel.target_id == target_id)
        if status:
            filters.append(ScientificValidationModel.status == status.value)
        if recommendation:
            filters.append(ScientificValidationModel.recommendation == recommendation.value)

        count_stmt = select(func.count(ScientificValidationModel.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await db.execute(count_stmt)).scalar_one() or 0)

        stmt = select(ScientificValidationModel)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(ScientificValidationModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await db.execute(stmt)).scalars().all()
        return [self._to_record(r) for r in rows], total

    async def mark_superseded(
        self,
        db: AsyncSession,
        previous_id: str,
        new_id: str,
        owner_id: str | None = None,
    ) -> None:
        prev = await self.get_run(db, previous_id, owner_id=owner_id)
        prev.status = ValidationRunStatus.SUPERSEDED
        prev.superseded_by = new_id
        prev.audit_log.append(f"Superseded by validation run '{new_id}'.")
        await self.save_run(db, prev, owner_id=owner_id)

    @staticmethod
    def _to_record(row: ScientificValidationModel) -> ValidationRunRecord:
        rec = ValidationRunRecord.model_validate(row.payload)
        rec.created_at = row.created_at
        return rec
