from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.entities import HypothesisModel
from app.hypothesis_generation.exceptions import HypothesisNotFoundError
from app.hypothesis_generation.schemas import (
    HypothesisCategory,
    HypothesisEvidenceItem,
    HypothesisRecord,
    HypothesisReviewStatus,
    HypothesisScoreBreakdown,
    HypothesisVariable,
    HypothesisVersionEntry,
    NullAlternativePair,
)


def _model_to_schema(row: HypothesisModel) -> HypothesisRecord:
    return HypothesisRecord(
        hypothesis_id=row.id,
        research_id=row.research_id,
        title=row.title,
        statement=row.statement,
        category=HypothesisCategory(row.category),
        domain=row.domain,
        version=row.version,
        research_question=row.research_question,
        source_gap_ids=list(row.source_gap_ids or []),
        problem_description=row.problem_description,
        scientific_concepts=list(row.scientific_concepts or []),
        entity_ids=list(row.entity_ids or []),
        paper_ids=list(row.paper_ids or []),
        document_ids=list(row.document_ids or []),
        proposed_relationship=row.proposed_relationship,
        proposed_mechanism=row.proposed_mechanism,
        mechanism_is_speculative=row.mechanism_is_speculative,
        variables=[HypothesisVariable.model_validate(v) for v in (row.variables or [])],
        system_scope=row.system_scope,
        boundary_conditions=list(row.boundary_conditions or []),
        null_alternative=(
            NullAlternativePair.model_validate(row.null_alternative)
            if row.null_alternative
            else None
        ),
        expected_observations=list(row.expected_observations or []),
        expected_direction=row.expected_direction,
        applicable_conditions=list(row.applicable_conditions or []),
        falsification_criteria=list(row.falsification_criteria or []),
        supporting_evidence=[
            HypothesisEvidenceItem.model_validate(e) for e in (row.supporting_evidence or [])
        ],
        contradictory_evidence=[
            HypothesisEvidenceItem.model_validate(e) for e in (row.contradictory_evidence or [])
        ],
        mechanistic_rationale=row.mechanistic_rationale,
        assumptions=list(row.assumptions or []),
        alternative_explanations=list(row.alternative_explanations or []),
        limitations=list(row.limitations or []),
        uncertainties=list(row.uncertainties or []),
        score_breakdown=HypothesisScoreBreakdown.model_validate(row.score_breakdown),
        overall_score=row.overall_score,
        evaluation_explanation=row.evaluation_explanation,
        quality_passed=row.quality_passed,
        quality_issues=list(row.quality_issues or []),
        review_status=HypothesisReviewStatus(row.review_status),
        reviewed_by=row.reviewed_by,
        reviewed_at=row.reviewed_at,
        review_notes=row.review_notes,
        version_history=[
            HypothesisVersionEntry.model_validate(vh) for vh in (row.version_history or [])
        ],
        warnings=list(row.warnings or []),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class HypothesisRepository:
    """Async SQLAlchemy repository for HypothesisRecord persistence."""

    async def upsert_hypotheses(
        self,
        db: AsyncSession,
        records: list[HypothesisRecord],
        *,
        owner_id: str | None = None,
    ) -> list[HypothesisRecord]:
        saved: list[HypothesisRecord] = []
        for rec in records:
            existing = await db.get(HypothesisModel, rec.hypothesis_id)
            if existing:
                existing.title = rec.title
                existing.statement = rec.statement
                existing.version = rec.version
                existing.system_scope = rec.system_scope
                existing.falsification_criteria = rec.falsification_criteria
                existing.score_breakdown = rec.score_breakdown.model_dump(mode="json")
                existing.overall_score = rec.overall_score
                existing.evaluation_explanation = rec.evaluation_explanation
                existing.version_history = [v.model_dump(mode="json") for v in rec.version_history]
                existing.warnings = rec.warnings
                saved.append(_model_to_schema(existing))
            else:
                row = HypothesisModel(
                    id=rec.hypothesis_id,
                    research_id=rec.research_id,
                    owner_id=owner_id,
                    title=rec.title,
                    statement=rec.statement,
                    category=rec.category.value,
                    domain=rec.domain,
                    version=rec.version,
                    research_question=rec.research_question,
                    source_gap_ids=rec.source_gap_ids,
                    problem_description=rec.problem_description,
                    scientific_concepts=rec.scientific_concepts,
                    entity_ids=rec.entity_ids,
                    paper_ids=rec.paper_ids,
                    document_ids=rec.document_ids,
                    proposed_relationship=rec.proposed_relationship,
                    proposed_mechanism=rec.proposed_mechanism,
                    mechanism_is_speculative=rec.mechanism_is_speculative,
                    variables=[v.model_dump(mode="json") for v in rec.variables],
                    system_scope=rec.system_scope,
                    boundary_conditions=rec.boundary_conditions,
                    null_alternative=(
                        rec.null_alternative.model_dump(mode="json")
                        if rec.null_alternative
                        else None
                    ),
                    expected_observations=rec.expected_observations,
                    expected_direction=rec.expected_direction,
                    applicable_conditions=rec.applicable_conditions,
                    falsification_criteria=rec.falsification_criteria,
                    supporting_evidence=[e.model_dump(mode="json") for e in rec.supporting_evidence],
                    contradictory_evidence=[e.model_dump(mode="json") for e in rec.contradictory_evidence],
                    mechanistic_rationale=rec.mechanistic_rationale,
                    assumptions=rec.assumptions,
                    alternative_explanations=rec.alternative_explanations,
                    limitations=rec.limitations,
                    uncertainties=rec.uncertainties,
                    score_breakdown=rec.score_breakdown.model_dump(mode="json"),
                    overall_score=rec.overall_score,
                    evaluation_explanation=rec.evaluation_explanation,
                    quality_passed=rec.quality_passed,
                    quality_issues=rec.quality_issues,
                    review_status=rec.review_status.value,
                    version_history=[v.model_dump(mode="json") for v in rec.version_history],
                    warnings=rec.warnings,
                )
                db.add(row)
                await db.flush()
                saved.append(_model_to_schema(row))

        await db.commit()
        return saved

    async def get_hypothesis(self, db: AsyncSession, hypothesis_id: str) -> HypothesisRecord:
        row = await db.get(HypothesisModel, hypothesis_id)
        if not row:
            raise HypothesisNotFoundError(f"Hypothesis '{hypothesis_id}' not found.")
        return _model_to_schema(row)

    async def list_hypotheses(
        self,
        db: AsyncSession,
        *,
        owner_id: str | None = None,
        research_id: str | None = None,
        domain: str | None = None,
        category: HypothesisCategory | None = None,
        gap_id: str | None = None,
        min_score: float | None = None,
        review_status: HypothesisReviewStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[int, list[HypothesisRecord]]:
        stmt = select(HypothesisModel)
        count_stmt = select(func.count(HypothesisModel.id))
        filters: list[ColumnElement[bool]] = []

        if owner_id:
            filters.append((HypothesisModel.owner_id == owner_id) | (HypothesisModel.owner_id.is_(None)))
        if research_id:
            filters.append(HypothesisModel.research_id == research_id)
        if domain:
            filters.append(HypothesisModel.domain == domain)
        if category:
            filters.append(HypothesisModel.category == category.value)
        if min_score is not None:
            filters.append(HypothesisModel.overall_score >= min_score)
        if review_status:
            filters.append(HypothesisModel.review_status == review_status.value)

        for flt in filters:
            stmt = stmt.where(flt)
            count_stmt = count_stmt.where(flt)

        if gap_id:
            # Filter JSON list cleanly in Python for SQLite/Postgres portability
            all_rows = (
                await db.scalars(stmt.order_by(HypothesisModel.overall_score.desc()))
            ).all()
            matched = [_model_to_schema(r) for r in all_rows if gap_id in (r.source_gap_ids or [])]
            start = (page - 1) * page_size
            return len(matched), matched[start : start + page_size]

        total = (await db.scalar(count_stmt)) or 0
        offset = (page - 1) * page_size
        rows = (
            await db.scalars(
                stmt.order_by(HypothesisModel.overall_score.desc())
                .offset(offset)
                .limit(page_size)
            )
        ).all()
        return total, [_model_to_schema(r) for r in rows]

    async def update_review(
        self,
        db: AsyncSession,
        *,
        hypothesis_id: str,
        status: HypothesisReviewStatus,
        notes: str | None,
        reviewed_by: str,
    ) -> HypothesisRecord:
        row = await db.get(HypothesisModel, hypothesis_id)
        if not row:
            raise HypothesisNotFoundError(f"Hypothesis '{hypothesis_id}' not found.")
        row.review_status = status.value
        row.review_notes = notes
        row.reviewed_by = reviewed_by
        row.reviewed_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(row)
        return _model_to_schema(row)
