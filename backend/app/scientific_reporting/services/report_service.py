from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.scientific_reporting.exceptions import (
    InvalidReportStateTransitionError,
    ReportSectionNotFoundError,
)
from app.scientific_reporting.renderers import ReportRendererService
from app.scientific_reporting.schemas.enums import (
    ExportFormat,
    HumanReportReviewStatus,
    ReportStatus,
)
from app.scientific_reporting.schemas.report import (
    DownstreamReportPayload,
    ExportRecord,
    ReportVersionEntry,
    ScientificReportRecord,
)
from app.scientific_reporting.schemas.request import (
    GenerateReportRequest,
    ReviewReportRequest,
    UpdateSectionRequest,
)
from app.scientific_reporting.services.citation_service import CitationService
from app.scientific_reporting.services.report_context_service import (
    ReportContextService,
)
from app.scientific_reporting.services.report_validation_service import (
    ReportValidationService,
)
from app.scientific_reporting.services.table_and_figure_service import (
    FigureGeneratorService,
    TableGeneratorService,
)
from app.scientific_reporting.services.template_and_narrative_service import (
    REPORT_TEMPLATES,
    NarrativeGeneratorService,
)


class ReportService:
    """Orchestrates context collection, narrative/table/figure assembly, validation, versioning, and export."""

    def __init__(
        self,
        context_service: ReportContextService | None = None,
        citation_service: CitationService | None = None,
        table_service: TableGeneratorService | None = None,
        figure_service: FigureGeneratorService | None = None,
        narrative_service: NarrativeGeneratorService | None = None,
        validation_service: ReportValidationService | None = None,
        renderer_service: ReportRendererService | None = None,
    ) -> None:
        self.context_service = context_service or ReportContextService()
        self.citation_service = citation_service or CitationService()
        self.table_service = table_service or TableGeneratorService()
        self.figure_service = figure_service or FigureGeneratorService()
        self.narrative_service = narrative_service or NarrativeGeneratorService()
        self.validation_service = validation_service or ReportValidationService()
        self.renderer_service = renderer_service or ReportRendererService()

    async def generate_report(
        self,
        db: AsyncSession,
        request: GenerateReportRequest,
        owner_id: str | None = None,
    ) -> ScientificReportRecord:
        ctx = await self.context_service.collect(db, request, owner_id=owner_id)
        template = REPORT_TEMPLATES[request.category]
        citations = self.citation_service.build_citations(
            ctx, request.external_citations, style=request.citation_style
        )
        tables = self.table_service.build_tables(ctx)
        figures = self.figure_service.build_figures(ctx) if request.generate_figures else []
        sections = self.narrative_service.build_sections(
            request=request,
            template=template,
            ctx=ctx,
            citations=citations,
            tables=tables,
            figures=figures,
        )

        report_id = f"rep_{uuid.uuid4().hex[:12]}"
        title = request.title or f"{template.name}: {request.domain}"

        record = ScientificReportRecord(
            report_id=report_id,
            title=title,
            category=request.category,
            template_id=template.template_id,
            citation_style=request.citation_style,
            status=ReportStatus.GENERATED,
            version=1,
            research_id=request.research_id,
            research_question=request.research_question,
            domain=request.domain,
            hypothesis_ids=[h.hypothesis_id for h in ctx.hypotheses],
            gap_ids=[g.gap_id for g in ctx.gaps],
            mathematical_analysis_ids=[m.analysis_id for m in ctx.math_analyses],
            experiment_design_ids=[e.design_id for e in ctx.experiments],
            simulation_ids=[s.simulation_id for s in ctx.simulations],
            review_ids=[r.review_id for r in ctx.reviews],
            validation_ids=[v.validation_id for v in ctx.validations],
            paper_ids=[c.source_id for c in citations if c.source_type == "paper"],
            sections=sections,
            citations=citations,
            tables=tables,
            figures=figures,
            version_history=[
                ReportVersionEntry(
                    version=1,
                    change_summary="Initial deterministic report generation.",
                    source_versions={
                        "hypotheses": str(len(ctx.hypotheses)),
                        "simulations": str(len(ctx.simulations)),
                        "validations": str(len(ctx.validations)),
                    },
                )
            ],
            warnings=list(ctx.warnings),
            unavailable_modules=list(ctx.unavailable_modules),
        )
        record.validation_result = self.validation_service.validate(record)
        record.downstream = DownstreamReportPayload(
            memory_handoff={
                "report_id": record.report_id,
                "version": record.version,
                "category": record.category.value,
                "hypothesis_ids": record.hypothesis_ids,
                "validation_ids": record.validation_ids,
                "validation_status": record.validation_result.status.value,
            },
            benchmarking_handoff={
                "report_id": record.report_id,
                "template_id": record.template_id,
                "sections_count": len(record.sections),
                "citations_count": len(record.citations),
                "tables_count": len(record.tables),
                "figures_count": len(record.figures),
                "validation_status": record.validation_result.status.value,
            },
        )
        return record

    def update_section(
        self,
        report: ScientificReportRecord,
        section_id: str,
        request: UpdateSectionRequest,
        updated_by: str,
    ) -> ScientificReportRecord:
        idx = next((i for i, s in enumerate(report.sections) if s.section_id == section_id), None)
        if idx is None:
            raise ReportSectionNotFoundError(
                f"Section '{section_id}' not found in report '{report.report_id}'."
            )
        sec = report.sections[idx]
        if request.heading:
            sec.heading = request.heading
        sec.blocks = list(request.blocks)
        report.version += 1
        report.status = ReportStatus.DRAFT
        report.updated_at = datetime.now(UTC)
        report.version_history.append(
            ReportVersionEntry(
                version=report.version,
                change_summary=request.change_summary,
                updated_by=updated_by,
            )
        )
        report.validation_result = self.validation_service.validate(report)
        return report

    def validate_report(self, report: ScientificReportRecord) -> ScientificReportRecord:
        report.validation_result = self.validation_service.validate(report)
        report.updated_at = datetime.now(UTC)
        return report

    def export_report(
        self,
        report: ScientificReportRecord,
        fmt: ExportFormat,
        filename_prefix: str | None = None,
    ) -> tuple[ScientificReportRecord, ExportRecord]:
        export_rec = self.renderer_service.export(report, fmt, filename_prefix=filename_prefix)
        report.exports.append(export_rec)
        report.status = ReportStatus.EXPORTED
        report.updated_at = datetime.now(UTC)
        return report, export_rec

    def review_report(
        self,
        report: ScientificReportRecord,
        request: ReviewReportRequest,
        reviewer_id: str,
    ) -> ScientificReportRecord:
        allowed = {
            HumanReportReviewStatus.NOT_REVIEWED: {
                HumanReportReviewStatus.UNDER_REVIEW,
                HumanReportReviewStatus.APPROVED_FOR_EXPORT,
                HumanReportReviewStatus.NEEDS_REVISION,
                HumanReportReviewStatus.REJECTED,
            },
            HumanReportReviewStatus.UNDER_REVIEW: {
                HumanReportReviewStatus.APPROVED_FOR_EXPORT,
                HumanReportReviewStatus.NEEDS_REVISION,
                HumanReportReviewStatus.REJECTED,
            },
            HumanReportReviewStatus.NEEDS_REVISION: {
                HumanReportReviewStatus.UNDER_REVIEW,
                HumanReportReviewStatus.APPROVED_FOR_EXPORT,
                HumanReportReviewStatus.REJECTED,
            },
            HumanReportReviewStatus.APPROVED_FOR_EXPORT: {
                HumanReportReviewStatus.UNDER_REVIEW,
                HumanReportReviewStatus.NEEDS_REVISION,
                HumanReportReviewStatus.REJECTED,
            },
            HumanReportReviewStatus.REJECTED: {
                HumanReportReviewStatus.UNDER_REVIEW,
                HumanReportReviewStatus.NEEDS_REVISION,
            },
        }
        cur = report.human_review.status
        if request.status != cur and request.status not in allowed.get(cur, set()):
            raise InvalidReportStateTransitionError(
                f"Cannot transition report review from {cur.value} to {request.status.value}."
            )
        report.human_review.status = request.status
        report.human_review.reviewer_id = reviewer_id
        report.human_review.reviewed_at = datetime.now(UTC)
        report.human_review.comments = request.comments
        if request.status == HumanReportReviewStatus.APPROVED_FOR_EXPORT:
            report.status = ReportStatus.APPROVED_FOR_EXPORT
        elif request.status == HumanReportReviewStatus.NEEDS_REVISION:
            report.status = ReportStatus.NEEDS_REVISION
        report.updated_at = datetime.now(UTC)
        return report
