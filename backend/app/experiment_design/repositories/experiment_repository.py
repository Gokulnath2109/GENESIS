from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import ExperimentDesignModel
from app.experiment_design.exceptions import ExperimentDesignNotFoundError
from app.experiment_design.schemas.experiment import (
    DesignStatus,
    ExperimentDesignRecord,
    FeasibilityStatus,
    StudyCategory,
)
from app.experiment_design.schemas.safety import SafetyReviewStatus


class ExperimentRepository:
    """Async repository for persisting, querying, and updating experiment designs."""

    async def save_design(
        self,
        db: AsyncSession,
        record: ExperimentDesignRecord,
        owner_id: str | None = None,
    ) -> ExperimentDesignRecord:
        existing = await db.get(ExperimentDesignModel, record.design_id)
        payload = record.model_dump(mode="json")
        if existing is not None:
            existing.title = record.title[:300]
            existing.description = record.description
            existing.category = record.category.value
            existing.status = record.status.value
            existing.feasibility_status = record.feasibility.status.value
            existing.safety_status = record.safety_review.safety_status.value
            existing.version = record.version
            existing.execution_status = record.execution_status
            existing.payload = payload
            await db.commit()
            await db.refresh(existing)
            return self._to_record(existing)

        model = ExperimentDesignModel(
            id=record.design_id,
            research_id=record.research_id,
            hypothesis_id=record.hypothesis_id,
            owner_id=owner_id,
            title=record.title[:300],
            description=record.description,
            category=record.category.value,
            status=record.status.value,
            feasibility_status=record.feasibility.status.value,
            safety_status=record.safety_review.safety_status.value,
            version=record.version,
            execution_status=record.execution_status,
            payload=payload,
        )
        db.add(model)
        await db.commit()
        await db.refresh(model)
        return self._to_record(model)

    async def save_many(
        self,
        db: AsyncSession,
        records: list[ExperimentDesignRecord],
        owner_id: str | None = None,
    ) -> list[ExperimentDesignRecord]:
        saved: list[ExperimentDesignRecord] = []
        for rec in records:
            saved.append(await self.save_design(db, rec, owner_id=owner_id))
        return saved

    async def get_design(self, db: AsyncSession, design_id: str) -> ExperimentDesignRecord:
        model = await db.get(ExperimentDesignModel, design_id)
        if model is None:
            raise ExperimentDesignNotFoundError(f"Experiment design '{design_id}' was not found.")
        return self._to_record(model)

    async def list_designs(
        self,
        db: AsyncSession,
        *,
        hypothesis_id: str | None = None,
        research_id: str | None = None,
        category: StudyCategory | None = None,
        feasibility_status: FeasibilityStatus | None = None,
        status: DesignStatus | None = None,
        safety_status: SafetyReviewStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ExperimentDesignRecord], int]:
        filters = []
        if hypothesis_id:
            filters.append(ExperimentDesignModel.hypothesis_id == hypothesis_id)
        if research_id:
            filters.append(ExperimentDesignModel.research_id == research_id)
        if category:
            filters.append(ExperimentDesignModel.category == category.value)
        if feasibility_status:
            filters.append(ExperimentDesignModel.feasibility_status == feasibility_status.value)
        if status:
            filters.append(ExperimentDesignModel.status == status.value)
        if safety_status:
            filters.append(ExperimentDesignModel.safety_status == safety_status.value)

        count_stmt = select(func.count(ExperimentDesignModel.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await db.execute(count_stmt)).scalar_one() or 0)

        stmt = select(ExperimentDesignModel)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(ExperimentDesignModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        models = (await db.execute(stmt)).scalars().all()
        return [self._to_record(m) for m in models], total

    @staticmethod
    def _to_record(model: ExperimentDesignModel) -> ExperimentDesignRecord:
        record = ExperimentDesignRecord.model_validate(model.payload)
        record.created_at = model.created_at
        record.updated_at = model.updated_at
        return record
