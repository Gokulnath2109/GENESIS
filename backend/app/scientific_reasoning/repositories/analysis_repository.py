from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import ScientificAnalysisModel
from app.scientific_reasoning.exceptions import AnalysisNotFoundError
from app.scientific_reasoning.schemas.analysis import (
    AnalysisStatus,
    ConstraintCheckResult,
    ScientificAnalysisRecord,
    StatisticalAnalysisResult,
)
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.uncertainty import SensitivityResult, UncertaintyResult
from app.scientific_reasoning.schemas.units import UnitCheckResult
from app.scientific_reasoning.schemas.variable import ModelAssumption, ScientificVariable


class AnalysisRepository:
    """Async repository for persisting and querying scientific reasoning analyses."""

    async def save_analysis(
        self,
        db: AsyncSession,
        record: ScientificAnalysisRecord,
        owner_id: str | None = None,
    ) -> ScientificAnalysisRecord:
        model = ScientificAnalysisModel(
            id=record.analysis_id,
            hypothesis_id=record.hypothesis_id,
            research_id=record.research_id,
            owner_id=owner_id,
            analysis_types=record.analysis_types,
            status=record.status.value,
            variables=[v.model_dump(mode="json") for v in record.variables],
            equations=[e.model_dump(mode="json") for e in record.equations],
            assumptions=[a.model_dump(mode="json") for a in record.assumptions],
            symbolic_results=record.symbolic_results,
            numerical_results=record.numerical_results,
            dimensional_checks=[d.model_dump(mode="json") for d in record.dimensional_checks],
            statistical_results=(
                record.statistical_results.model_dump(mode="json")
                if record.statistical_results is not None
                else None
            ),
            uncertainty_results=(
                record.uncertainty_results.model_dump(mode="json")
                if record.uncertainty_results is not None
                else None
            ),
            sensitivity_results=(
                record.sensitivity_results.model_dump(mode="json")
                if record.sensitivity_results is not None
                else None
            ),
            constraint_checks=[c.model_dump(mode="json") for c in record.constraint_checks],
            derivation_steps=record.derivation_steps,
            explanation=record.explanation,
            missing_parameters=record.missing_parameters,
            warnings=record.warnings,
            limitations=record.limitations,
        )
        db.add(model)
        await db.commit()
        await db.refresh(model)
        return self._to_record(model)

    async def get_analysis(self, db: AsyncSession, analysis_id: str) -> ScientificAnalysisRecord:
        stmt = select(ScientificAnalysisModel).where(ScientificAnalysisModel.id == analysis_id)
        model = (await db.execute(stmt)).scalar_one_or_none()
        if model is None:
            raise AnalysisNotFoundError(f"Scientific analysis '{analysis_id}' was not found.")
        return self._to_record(model)

    async def list_analyses(
        self,
        db: AsyncSession,
        hypothesis_id: str | None = None,
        research_id: str | None = None,
        status: AnalysisStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ScientificAnalysisRecord], int]:
        filters = []
        if hypothesis_id:
            filters.append(ScientificAnalysisModel.hypothesis_id == hypothesis_id)
        if research_id:
            filters.append(ScientificAnalysisModel.research_id == research_id)
        if status:
            filters.append(ScientificAnalysisModel.status == status.value)

        count_stmt = select(func.count(ScientificAnalysisModel.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await db.execute(count_stmt)).scalar_one() or 0)

        stmt = select(ScientificAnalysisModel)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(ScientificAnalysisModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        models = (await db.execute(stmt)).scalars().all()
        return [self._to_record(m) for m in models], total

    @staticmethod
    def _to_record(model: ScientificAnalysisModel) -> ScientificAnalysisRecord:
        return ScientificAnalysisRecord(
            analysis_id=model.id,
            hypothesis_id=model.hypothesis_id,
            research_id=model.research_id,
            analysis_types=model.analysis_types,
            status=AnalysisStatus(model.status),
            variables=[ScientificVariable.model_validate(v) for v in model.variables],
            equations=[ScientificEquation.model_validate(e) for e in model.equations],
            assumptions=[ModelAssumption.model_validate(a) for a in model.assumptions],
            symbolic_results=model.symbolic_results,
            numerical_results=model.numerical_results,
            dimensional_checks=[UnitCheckResult.model_validate(d) for d in model.dimensional_checks],
            statistical_results=(
                StatisticalAnalysisResult.model_validate(model.statistical_results)
                if model.statistical_results is not None
                else None
            ),
            uncertainty_results=(
                UncertaintyResult.model_validate(model.uncertainty_results)
                if model.uncertainty_results is not None
                else None
            ),
            sensitivity_results=(
                SensitivityResult.model_validate(model.sensitivity_results)
                if model.sensitivity_results is not None
                else None
            ),
            constraint_checks=[ConstraintCheckResult.model_validate(c) for c in model.constraint_checks],
            derivation_steps=model.derivation_steps,
            explanation=model.explanation,
            missing_parameters=model.missing_parameters,
            warnings=model.warnings,
            limitations=model.limitations,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
