from __future__ import annotations

import json
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import SimulationJobModel, SimulationModelRecord
from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    SimulationCancelledError,
    SimulationModelNotFoundError,
    SimulationNotFoundError,
)
from app.scientific_simulation.schemas.model import ModelCategory, SimulationModelSpec
from app.scientific_simulation.schemas.simulation_result import (
    SimulationJobRecord,
    SimulationResultsPageResponse,
    SimulationRunRecord,
    SimulationStatus,
)


class SimulationRepository:
    """Async repository for simulation models, jobs, and paginated result retrieval."""

    async def save_model(
        self,
        db: AsyncSession,
        model_spec: SimulationModelSpec,
        owner_id: str | None = None,
    ) -> SimulationModelSpec:
        model_id = model_spec.model_id or f"mod_{uuid.uuid4().hex[:10]}"
        spec_with_id = model_spec.model_copy(update={"model_id": model_id})
        row = SimulationModelRecord(
            id=model_id,
            owner_id=owner_id,
            name=spec_with_id.name[:300],
            category=spec_with_id.category.value,
            domain=spec_with_id.domain,
            hypothesis_id=spec_with_id.hypothesis_id,
            experiment_design_id=spec_with_id.experiment_design_id,
            payload=spec_with_id.model_dump(mode="json"),
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return SimulationModelSpec.model_validate(row.payload)

    async def get_model(
        self,
        db: AsyncSession,
        model_id: str,
    ) -> SimulationModelSpec:
        row = await db.get(SimulationModelRecord, model_id)
        if row is None:
            raise SimulationModelNotFoundError(f"Simulation model '{model_id}' was not found.")
        return SimulationModelSpec.model_validate(row.payload)

    async def save_job(
        self,
        db: AsyncSession,
        job: SimulationJobRecord,
        owner_id: str | None = None,
    ) -> SimulationJobRecord:
        existing = await db.get(SimulationJobModel, job.simulation_id)
        payload = job.model_dump(mode="json")
        if existing is not None:
            existing.status = job.status.value
            existing.storage_ref = job.storage_ref
            existing.payload = payload
            await db.commit()
            await db.refresh(existing)
            return SimulationJobRecord.model_validate(existing.payload)

        row = SimulationJobModel(
            id=job.simulation_id,
            model_id=job.model_id,
            hypothesis_id=job.hypothesis_id,
            experiment_design_id=job.experiment_design_id,
            research_id=job.research_id,
            owner_id=owner_id,
            model_name=job.model_name[:300],
            category=job.category.value,
            status=job.status.value,
            storage_ref=job.storage_ref,
            payload=payload,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return SimulationJobRecord.model_validate(row.payload)

    async def get_job(
        self,
        db: AsyncSession,
        simulation_id: str,
        owner_id: str | None = None,
    ) -> SimulationJobRecord:
        row = await db.get(SimulationJobModel, simulation_id)
        if row is None:
            raise SimulationNotFoundError(f"Simulation '{simulation_id}' was not found.")
        if owner_id is not None and row.owner_id is not None and row.owner_id != owner_id:
            raise SimulationNotFoundError(f"Simulation '{simulation_id}' was not found.")
        return SimulationJobRecord.model_validate(row.payload)

    async def list_jobs(
        self,
        db: AsyncSession,
        *,
        owner_id: str | None = None,
        model_id: str | None = None,
        hypothesis_id: str | None = None,
        experiment_design_id: str | None = None,
        category: ModelCategory | None = None,
        status: SimulationStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[SimulationJobRecord], int]:
        filters = []
        if owner_id:
            filters.append(SimulationJobModel.owner_id == owner_id)
        if model_id:
            filters.append(SimulationJobModel.model_id == model_id)
        if hypothesis_id:
            filters.append(SimulationJobModel.hypothesis_id == hypothesis_id)
        if experiment_design_id:
            filters.append(SimulationJobModel.experiment_design_id == experiment_design_id)
        if category:
            filters.append(SimulationJobModel.category == category.value)
        if status:
            filters.append(SimulationJobModel.status == status.value)

        count_stmt = select(func.count(SimulationJobModel.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await db.execute(count_stmt)).scalar_one() or 0)

        stmt = select(SimulationJobModel)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(SimulationJobModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await db.execute(stmt)).scalars().all()
        return [SimulationJobRecord.model_validate(r.payload) for r in rows], total

    async def cancel_job(
        self,
        db: AsyncSession,
        simulation_id: str,
        owner_id: str | None = None,
    ) -> SimulationJobRecord:
        job = await self.get_job(db, simulation_id, owner_id=owner_id)
        if job.status not in (
            SimulationStatus.QUEUED,
            SimulationStatus.VALIDATING,
            SimulationStatus.RUNNING,
        ):
            raise SimulationCancelledError(
                f"Cannot cancel simulation '{simulation_id}' in terminal status '{job.status.value}'."
            )
        job.status = SimulationStatus.CANCELLED
        return await self.save_job(db, job, owner_id=owner_id)

    async def get_paginated_results(
        self,
        db: AsyncSession,
        simulation_id: str,
        *,
        run_index: int = 0,
        offset: int = 0,
        limit: int = 200,
        owner_id: str | None = None,
    ) -> SimulationResultsPageResponse:
        job = await self.get_job(db, simulation_id, owner_id=owner_id)
        runs = job.runs
        if job.storage_ref:
            storage_path = Path(get_simulation_config().storage_dir) / Path(job.storage_ref).name
            if storage_path.exists():
                raw = json.loads(storage_path.read_text(encoding="utf-8"))
                runs = [SimulationRunRecord.model_validate(r) for r in raw]

        if not runs or run_index >= len(runs):
            raise SimulationNotFoundError(f"Run index {run_index} not found for simulation '{simulation_id}'.")

        run = runs[run_index]
        total_points = len(run.coordinates)
        sliced_coords = run.coordinates[offset : offset + limit]
        sliced_series = {k: v[offset : offset + limit] for k, v in run.series.items()}

        return SimulationResultsPageResponse(
            simulation_id=simulation_id,
            run_id=run.run_id,
            offset=offset,
            limit=limit,
            total_points=total_points,
            coordinates=sliced_coords,
            series=sliced_series,
            scalar_outputs=run.scalar_outputs,
        )
