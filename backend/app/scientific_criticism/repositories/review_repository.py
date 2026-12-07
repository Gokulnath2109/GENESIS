from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import ScientificReviewModel
from app.scientific_criticism.exceptions import ReviewNotFoundError
from app.scientific_criticism.schemas.enums import (
    ReadinessRecommendation,
    ReviewStatus,
    ReviewTargetType,
)
from app.scientific_criticism.schemas.review import ScientificReviewRecord


class ReviewRepository:
    """Async repository for persisting and querying scientific reviews and debate histories."""

    async def save_review(
        self,
        db: AsyncSession,
        record: ScientificReviewRecord,
        owner_id: str | None = None,
    ) -> ScientificReviewRecord:
        existing = await db.get(ScientificReviewModel, record.review_id)
        payload = record.model_dump(mode="json")
        readiness_val = (
            record.final_assessment.readiness.value if record.final_assessment else None
        )
        if existing is not None:
            existing.title = record.title[:300]
            existing.status = record.status.value
            existing.readiness = readiness_val
            existing.human_review_status = record.human_review.status.value
            existing.version = record.version
            existing.payload = payload
            await db.commit()
            await db.refresh(existing)
            return self._to_record(existing)

        row = ScientificReviewModel(
            id=record.review_id,
            owner_id=owner_id,
            research_id=record.research_id,
            title=record.title[:300],
            target_type=record.target_type.value,
            target_id=record.target_id,
            status=record.status.value,
            readiness=readiness_val,
            human_review_status=record.human_review.status.value,
            version=record.version,
            payload=payload,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return self._to_record(row)

    async def get_review(
        self,
        db: AsyncSession,
        review_id: str,
        owner_id: str | None = None,
    ) -> ScientificReviewRecord:
        row = await db.get(ScientificReviewModel, review_id)
        if row is None:
            raise ReviewNotFoundError(f"Scientific review '{review_id}' was not found.")
        if owner_id is not None and row.owner_id is not None and row.owner_id != owner_id:
            raise ReviewNotFoundError(f"Scientific review '{review_id}' was not found.")
        return self._to_record(row)

    async def list_reviews(
        self,
        db: AsyncSession,
        *,
        owner_id: str | None = None,
        target_type: ReviewTargetType | None = None,
        target_id: str | None = None,
        status: ReviewStatus | None = None,
        readiness: ReadinessRecommendation | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ScientificReviewRecord], int]:
        filters = []
        if owner_id:
            filters.append(ScientificReviewModel.owner_id == owner_id)
        if target_type:
            filters.append(ScientificReviewModel.target_type == target_type.value)
        if target_id:
            filters.append(ScientificReviewModel.target_id == target_id)
        if status:
            filters.append(ScientificReviewModel.status == status.value)
        if readiness:
            filters.append(ScientificReviewModel.readiness == readiness.value)

        count_stmt = select(func.count(ScientificReviewModel.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await db.execute(count_stmt)).scalar_one() or 0)

        stmt = select(ScientificReviewModel)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(ScientificReviewModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await db.execute(stmt)).scalars().all()
        return [self._to_record(r) for r in rows], total

    @staticmethod
    def _to_record(row: ScientificReviewModel) -> ScientificReviewRecord:
        rec = ScientificReviewRecord.model_validate(row.payload)
        rec.created_at = row.created_at
        rec.updated_at = row.updated_at
        return rec
