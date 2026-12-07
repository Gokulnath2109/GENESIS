from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import ResearchGapModel
from app.research_gaps.exceptions import GapNotFoundError
from app.research_gaps.schemas.gap import (
    ConfidenceLevel,
    GapCategory,
    GapEvidenceItem,
    GapValidationStatus,
    ResearchGapCandidate,
    ResearchOpportunity,
    ScoreBreakdown,
)


def _model_to_schema(row: ResearchGapModel) -> ResearchGapCandidate:
    return ResearchGapCandidate(
        gap_id=row.id,
        research_id=row.research_id,
        title=row.title,
        description=row.description,
        category=GapCategory(row.category),
        domain=row.domain,
        scientific_concepts=list(row.scientific_concepts or []),
        entity_ids=list(row.entity_ids or []),
        paper_ids=list(row.paper_ids or []),
        document_ids=list(row.document_ids or []),
        supporting_evidence=[GapEvidenceItem.model_validate(e) for e in (row.supporting_evidence or [])],
        contradictory_evidence=[GapEvidenceItem.model_validate(e) for e in (row.contradictory_evidence or [])],
        detection_method=row.detection_method,
        detection_rationale=row.detection_rationale,
        is_explicit=row.is_explicit,
        confidence_score=row.confidence_score,
        confidence_level=ConfidenceLevel(row.confidence_level),
        importance_score=row.importance_score,
        novelty_estimate=row.novelty_estimate,
        evidence_coverage_estimate=row.evidence_coverage_estimate,
        score_breakdown=ScoreBreakdown.model_validate(row.score_breakdown),
        validation_status=GapValidationStatus(row.validation_status),
        validation_explanation=row.validation_explanation,
        reviewed_by=row.reviewed_by,
        reviewed_at=row.reviewed_at,
        opportunities=[ResearchOpportunity.model_validate(o) for o in (row.opportunities or [])],
        warnings=list(row.warnings or []),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class GapRepository:
    """Async SQLAlchemy repository for ResearchGapCandidate persistence."""

    async def upsert_gaps(
        self,
        db: AsyncSession,
        gaps: list[ResearchGapCandidate],
        *,
        owner_id: str | None = None,
    ) -> list[ResearchGapCandidate]:
        saved: list[ResearchGapCandidate] = []
        for gap in gaps:
            existing = await db.get(ResearchGapModel, gap.gap_id)
            if existing:
                # Preserve human-reviewed validation status if already reviewed
                if existing.reviewed_by is None:
                    existing.validation_status = gap.validation_status.value
                    existing.validation_explanation = gap.validation_explanation
                existing.confidence_score = gap.confidence_score
                existing.confidence_level = gap.confidence_level.value
                existing.importance_score = gap.importance_score
                existing.novelty_estimate = gap.novelty_estimate
                existing.evidence_coverage_estimate = gap.evidence_coverage_estimate
                existing.score_breakdown = gap.score_breakdown.model_dump(mode="json")
                existing.supporting_evidence = [e.model_dump(mode="json") for e in gap.supporting_evidence]
                existing.contradictory_evidence = [e.model_dump(mode="json") for e in gap.contradictory_evidence]
                existing.opportunities = [o.model_dump(mode="json") for o in gap.opportunities]
                existing.warnings = gap.warnings
                saved.append(_model_to_schema(existing))
            else:
                row = ResearchGapModel(
                    id=gap.gap_id,
                    research_id=gap.research_id,
                    owner_id=owner_id,
                    title=gap.title,
                    description=gap.description,
                    category=gap.category.value,
                    domain=gap.domain,
                    scientific_concepts=gap.scientific_concepts,
                    entity_ids=gap.entity_ids,
                    paper_ids=gap.paper_ids,
                    document_ids=gap.document_ids,
                    supporting_evidence=[e.model_dump(mode="json") for e in gap.supporting_evidence],
                    contradictory_evidence=[e.model_dump(mode="json") for e in gap.contradictory_evidence],
                    detection_method=gap.detection_method,
                    detection_rationale=gap.detection_rationale,
                    is_explicit=gap.is_explicit,
                    confidence_score=gap.confidence_score,
                    confidence_level=gap.confidence_level.value,
                    importance_score=gap.importance_score,
                    novelty_estimate=gap.novelty_estimate,
                    evidence_coverage_estimate=gap.evidence_coverage_estimate,
                    score_breakdown=gap.score_breakdown.model_dump(mode="json"),
                    validation_status=gap.validation_status.value,
                    validation_explanation=gap.validation_explanation,
                    opportunities=[o.model_dump(mode="json") for o in gap.opportunities],
                    warnings=gap.warnings,
                )
                db.add(row)
                await db.flush()
                saved.append(_model_to_schema(row))

        await db.commit()
        return saved

    async def get_gap(self, db: AsyncSession, gap_id: str) -> ResearchGapCandidate:
        row = await db.get(ResearchGapModel, gap_id)
        if not row:
            raise GapNotFoundError(f"Research gap '{gap_id}' not found.")
        return _model_to_schema(row)

    async def list_gaps(
        self,
        db: AsyncSession,
        *,
        owner_id: str | None = None,
        research_id: str | None = None,
        category: GapCategory | None = None,
        domain: str | None = None,
        min_confidence: float | None = None,
        min_importance: float | None = None,
        validation_status: GapValidationStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[int, list[ResearchGapCandidate]]:
        stmt = select(ResearchGapModel)
        count_stmt = select(func.count(ResearchGapModel.id))

        filters: list[ColumnElement[bool]] = []
        if owner_id:
            filters.append((ResearchGapModel.owner_id == owner_id) | (ResearchGapModel.owner_id.is_(None)))
        if research_id:
            filters.append(ResearchGapModel.research_id == research_id)
        if category:
            filters.append(ResearchGapModel.category == category.value)
        if domain:
            filters.append(ResearchGapModel.domain == domain)
        if min_confidence is not None:
            filters.append(ResearchGapModel.confidence_score >= min_confidence)
        if min_importance is not None:
            filters.append(ResearchGapModel.importance_score >= min_importance)
        if validation_status:
            filters.append(ResearchGapModel.validation_status == validation_status.value)

        for flt in filters:
            stmt = stmt.where(flt)
            count_stmt = count_stmt.where(flt)

        total = (await db.scalar(count_stmt)) or 0
        offset = (page - 1) * page_size
        rows = (
            await db.scalars(
                stmt.order_by(ResearchGapModel.importance_score.desc(), ResearchGapModel.confidence_score.desc())
                .offset(offset)
                .limit(page_size)
            )
        ).all()
        return total, [_model_to_schema(r) for r in rows]

    async def update_validation(
        self,
        db: AsyncSession,
        *,
        gap_id: str,
        status: GapValidationStatus,
        explanation: str | None,
        reviewed_by: str,
    ) -> ResearchGapCandidate:
        row = await db.get(ResearchGapModel, gap_id)
        if not row:
            raise GapNotFoundError(f"Research gap '{gap_id}' not found.")
        row.validation_status = status.value
        if explanation is not None:
            row.validation_explanation = explanation
        row.reviewed_by = reviewed_by
        row.reviewed_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(row)
        return _model_to_schema(row)
