from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.scientific_reporting.schemas.enums import ContentBlockType, ReportCategory
from app.scientific_reporting.schemas.report import (
    CitationEntry,
    ContentBlock,
    ReportFigure,
    ReportSection,
    ReportTable,
)
from app.scientific_reporting.schemas.request import GenerateReportRequest
from app.scientific_reporting.services.report_context_service import (
    CollectedReportContext,
)


@dataclass(frozen=True)
class ReportTemplate:
    template_id: str
    name: str
    description: str
    section_types: tuple[str, ...]


REPORT_TEMPLATES: dict[ReportCategory, ReportTemplate] = {
    ReportCategory.INTEGRATED_RESEARCH: ReportTemplate(
        "tpl-integrated-v1",
        "Integrated Scientific Research Report",
        "Comprehensive multi-module report across literature, gaps, hypotheses, math, experiments, simulations, criticism, and validation.",
        (
            "abstract",
            "research_gaps",
            "hypotheses",
            "mathematical_analysis",
            "experiment_design",
            "simulations",
            "criticism",
            "validation",
            "limitations_and_conclusions",
            "references",
        ),
    ),
    ReportCategory.LITERATURE_REVIEW: ReportTemplate(
        "tpl-literature-v1",
        "Literature Review Report",
        "Structured synthesis of retrieved bibliographic sources and evidence limitations.",
        ("abstract", "research_gaps", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.RESEARCH_GAP: ReportTemplate(
        "tpl-gap-v1",
        "Research Gap Analysis Report",
        "Documents explicit and inferred research gaps with confidence explanations.",
        ("abstract", "research_gaps", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.HYPOTHESIS_DEVELOPMENT: ReportTemplate(
        "tpl-hypothesis-v1",
        "Hypothesis Development Report",
        "Structured presentation of candidate hypotheses, variables, and falsification criteria.",
        ("abstract", "hypotheses", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.MATHEMATICAL_ANALYSIS: ReportTemplate(
        "tpl-math-v1",
        "Mathematical Analysis Report",
        "Symbolic, numerical, dimensional, sensitivity, and uncertainty analysis report.",
        ("abstract", "mathematical_analysis", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.EXPERIMENT_DESIGN: ReportTemplate(
        "tpl-experiment-v1",
        "Experiment Design Report",
        "Proposed experimental protocol, DOE matrix, sample-size assumptions, and safety gates.",
        ("abstract", "experiment_design", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.SIMULATION_REPORT: ReportTemplate(
        "tpl-simulation-v1",
        "Scientific Simulation Report",
        "Computational model predictions, solver diagnostics, and numerical verification.",
        ("abstract", "simulations", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.SCIENTIFIC_CRITICISM: ReportTemplate(
        "tpl-criticism-v1",
        "Scientific Criticism & Debate Report",
        "Multi-perspective criticisms, arguments, rebuttals, and unresolved disagreements.",
        ("abstract", "criticism", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.SCIENTIFIC_VALIDATION: ReportTemplate(
        "tpl-validation-v1",
        "Scientific Validation Report",
        "Multi-level validation criteria, outcomes, blocking issues, and scope.",
        ("abstract", "validation", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.RESEARCH_PROPOSAL: ReportTemplate(
        "tpl-proposal-v1",
        "Research Proposal Draft",
        "Structured proposal draft from gaps, hypotheses, and proposed experimental plans.",
        ("abstract", "research_gaps", "hypotheses", "experiment_design", "limitations_and_conclusions", "references"),
    ),
    ReportCategory.TECHNICAL_SUMMARY: ReportTemplate(
        "tpl-tech-summary-v1",
        "Technical Research Summary",
        "Concise summary of key models, simulations, and validation outcomes.",
        ("abstract", "mathematical_analysis", "simulations", "validation", "limitations_and_conclusions"),
    ),
    ReportCategory.REPRODUCIBILITY_REPORT: ReportTemplate(
        "tpl-repro-v1",
        "Reproducibility Report",
        "Audits seeds, model hashes, equations, and reproducibility metadata.",
        ("abstract", "mathematical_analysis", "simulations", "validation", "limitations_and_conclusions"),
    ),
}


def _bid() -> str:
    return f"blk_{uuid.uuid4().hex[:8]}"


class NarrativeGeneratorService:
    """Deterministic, evidence-bounded scientific section builder."""

    def build_sections(
        self,
        *,
        request: GenerateReportRequest,
        template: ReportTemplate,
        ctx: CollectedReportContext,
        citations: list[CitationEntry],
        tables: list[ReportTable],
        figures: list[ReportFigure],
    ) -> list[ReportSection]:
        section_types = (
            tuple(request.included_sections)
            if request.included_sections
            else template.section_types
        )
        sections: list[ReportSection] = []
        order = 1

        for stype in section_types:
            sec = self._build_one_section(
                stype=stype,
                order=order,
                request=request,
                ctx=ctx,
                citations=citations,
                tables=tables,
                figures=figures,
            )
            if sec is not None:
                sections.append(sec)
                order += 1
        return sections

    def _build_one_section(
        self,
        *,
        stype: str,
        order: int,
        request: GenerateReportRequest,
        ctx: CollectedReportContext,
        citations: list[CitationEntry],
        tables: list[ReportTable],
        figures: list[ReportFigure],
    ) -> ReportSection | None:
        if stype == "abstract":
            rq = request.research_question or (
                ctx.hypotheses[0].research_question if ctx.hypotheses else "Scientific investigation."
            )
            summary_parts = [
                f"Research Question: {rq}",
                f"Domain: {request.domain}.",
                f"Compiled {len(ctx.gaps)} research gap(s), {len(ctx.hypotheses)} hypothesis(es), "
                f"{len(ctx.math_analyses)} mathematical analysis(es), {len(ctx.experiments)} experiment design(s), "
                f"{len(ctx.simulations)} simulation(s), {len(ctx.reviews)} scientific review(s), "
                f"and {len(ctx.validations)} validation run(s).",
            ]
            return ReportSection(
                section_id="sec_abstract",
                heading="Abstract & Scope",
                section_type="abstract",
                order=order,
                blocks=[
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.PARAGRAPH,
                        text=" ".join(summary_parts),
                    ),
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.CALLOUT,
                        text=(
                            "Scientific Integrity Notice: This report is generated deterministically from "
                            "PROJECT GENESIS module outputs. Proposed experiments are not executed results, "
                            "and simulations represent model-based predictions rather than empirical observations."
                        ),
                    ),
                ],
            )

        if stype == "research_gaps":
            if not ctx.gaps:
                return None
            items = [
                f"[{g.category.value}] {g.title} (confidence: {g.confidence_score:.1f}/100): {g.description}"
                for g in ctx.gaps
            ]
            return ReportSection(
                section_id="sec_gaps",
                heading="Identified Research Gaps",
                section_type="research_gaps",
                order=order,
                blocks=[
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.BULLET_LIST, items=items)
                ],
                source_references=[g.gap_id for g in ctx.gaps],
            )

        if stype == "hypotheses":
            if not ctx.hypotheses:
                return None
            blocks: list[ContentBlock] = [
                ContentBlock(
                    block_id=_bid(),
                    block_type=ContentBlockType.PARAGRAPH,
                    text="The following candidate hypotheses are structured scientific proposals requiring empirical validation:",
                )
            ]
            for h in ctx.hypotheses:
                blocks.append(
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.PARAGRAPH,
                        text=f"{h.title} ({h.category.value}): {h.statement} Rationale: {h.mechanistic_rationale}",
                        citation_keys=list(h.paper_ids),
                    )
                )
            t_ids = [t.table_id for t in tables if t.table_id == "tbl_hypotheses"]
            for tid in t_ids:
                blocks.append(
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.TABLE, table_id=tid)
                )
            return ReportSection(
                section_id="sec_hypotheses",
                heading="Candidate Hypotheses",
                section_type="hypotheses",
                order=order,
                blocks=blocks,
                source_references=[h.hypothesis_id for h in ctx.hypotheses],
                citation_keys=[pid for h in ctx.hypotheses for pid in h.paper_ids],
                table_ids=t_ids,
            )

        if stype == "mathematical_analysis":
            if not ctx.math_analyses:
                return None
            blocks = []
            for m in ctx.math_analyses:
                blocks.append(
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.PARAGRAPH,
                        text=f"Analysis {m.analysis_id} (Status: {m.status.value}): {m.explanation}",
                    )
                )
                for eq in m.equations:
                    blocks.append(
                        ContentBlock(
                            block_id=_bid(),
                            block_type=ContentBlockType.EQUATION,
                            equation_latex=eq.expression,
                            text=eq.name,
                        )
                    )
            t_ids = [t.table_id for t in tables if t.table_id == "tbl_math_results"]
            for tid in t_ids:
                blocks.append(
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.TABLE, table_id=tid)
                )
            return ReportSection(
                section_id="sec_math",
                heading="Mathematical Formulation & Analysis",
                section_type="mathematical_analysis",
                order=order,
                blocks=blocks,
                source_references=[m.analysis_id for m in ctx.math_analyses],
                table_ids=t_ids,
            )

        if stype == "experiment_design":
            if not ctx.experiments:
                return None
            items = [
                f"{e.title} ({e.category.value}, execution={e.execution_status}, "
                f"feasibility={e.feasibility.status.value}, safety={e.safety_review.safety_status.value})"
                for e in ctx.experiments
            ]
            return ReportSection(
                section_id="sec_experiments",
                heading="Proposed Experimental Designs",
                section_type="experiment_design",
                order=order,
                blocks=[
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.CALLOUT,
                        text="Note: Experimental designs listed below are proposed plans (PROPOSED_NOT_EXECUTED), not completed experiments.",
                    ),
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.BULLET_LIST, items=items),
                ],
                source_references=[e.design_id for e in ctx.experiments],
            )

        if stype == "simulations":
            if not ctx.simulations:
                return None
            blocks = [
                ContentBlock(
                    block_id=_bid(),
                    block_type=ContentBlockType.PARAGRAPH,
                    text="Computational simulations were executed under explicit model assumptions. Outputs below are simulated predictions:",
                )
            ]
            for s in ctx.simulations:
                blocks.append(
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.PARAGRAPH,
                        text=(
                            f"Simulation {s.simulation_id} ({s.model_name}, solver={s.reproducibility.solver_method}): "
                            f"status={s.status.value}, verification={s.validation_report.validation_status.value}."
                        ),
                    )
                )
            t_ids = [t.table_id for t in tables if t.table_id == "tbl_simulation_summary"]
            for tid in t_ids:
                blocks.append(
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.TABLE, table_id=tid)
                )
            f_ids = [f.figure_id for f in figures]
            for fid in f_ids:
                blocks.append(
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.FIGURE, figure_id=fid)
                )
            return ReportSection(
                section_id="sec_simulations",
                heading="Computational Simulations",
                section_type="simulations",
                order=order,
                blocks=blocks,
                source_references=[s.simulation_id for s in ctx.simulations],
                table_ids=t_ids,
                figure_ids=f_ids,
            )

        if stype == "criticism":
            if not ctx.reviews:
                return None
            items = []
            for r in ctx.reviews:
                readiness = r.final_assessment.readiness.value if r.final_assessment else "UNASSESSED"
                items.append(
                    f"Review {r.review_id}: {len(r.criticisms)} criticism(s), "
                    f"consensus={r.consensus.category.value if r.consensus else 'N/A'}, readiness={readiness}."
                )
                for c in r.criticisms[:5]:
                    items.append(f"  - [{c.severity.value}] {c.description} (status={c.resolution_status.value})")
            return ReportSection(
                section_id="sec_criticism",
                heading="Scientific Criticism & Alternative Explanations",
                section_type="criticism",
                order=order,
                blocks=[
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.BULLET_LIST, items=items)
                ],
                source_references=[r.review_id for r in ctx.reviews],
            )

        if stype == "validation":
            if not ctx.validations:
                return None
            blocks = []
            for v in ctx.validations:
                rec = v.assessment.overall_recommendation.value if v.assessment else "NOT_RUN"
                blocks.append(
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.PARAGRAPH,
                        text=f"Validation {v.validation_id} (scope: {v.scope}): recommendation={rec}.",
                    )
                )
            t_ids = [t.table_id for t in tables if t.table_id == "tbl_validation_summary"]
            for tid in t_ids:
                blocks.append(
                    ContentBlock(block_id=_bid(), block_type=ContentBlockType.TABLE, table_id=tid)
                )
            return ReportSection(
                section_id="sec_validation",
                heading="Scientific Validation Assessment",
                section_type="validation",
                order=order,
                blocks=blocks,
                source_references=[v.validation_id for v in ctx.validations],
                table_ids=t_ids,
            )

        if stype == "limitations_and_conclusions":
            lims: list[str] = [
                "Machine-generated analyses, simulations, and reviews do not substitute for independent experimental confirmation."
            ]
            for h in ctx.hypotheses:
                lims.extend(h.limitations[:2])
            for m in ctx.math_analyses:
                lims.extend(m.limitations[:2])
            for s in ctx.simulations:
                lims.extend(s.validation_report.limitations[:2])
            for v in ctx.validations:
                if v.assessment:
                    lims.extend(v.assessment.evidence_limitations[:2])
            dedup_lims = list(dict.fromkeys(lims))
            return ReportSection(
                section_id="sec_limitations",
                heading="Limitations, Uncertainty & Conclusions",
                section_type="limitations_and_conclusions",
                order=order,
                blocks=[
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.PARAGRAPH,
                        text=(
                            "Conclusions are strictly bounded to the validated scope of the referenced artifacts. "
                            "Unresolved uncertainties and missing empirical observations remain open for future investigation."
                        ),
                    ),
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.BULLET_LIST,
                        items=dedup_lims,
                    ),
                ],
            )

        if stype == "references":
            if not citations:
                return None
            return ReportSection(
                section_id="sec_references",
                heading="References",
                section_type="references",
                order=order,
                blocks=[
                    ContentBlock(
                        block_id=_bid(),
                        block_type=ContentBlockType.NUMBERED_LIST,
                        items=[c.formatted_text for c in citations],
                    )
                ],
                citation_keys=[c.citation_key for c in citations],
            )

        return None
