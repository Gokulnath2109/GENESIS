from __future__ import annotations

import uuid
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw

from app.scientific_reporting.config import get_reporting_config
from app.scientific_reporting.schemas.report import ReportFigure, ReportTable
from app.scientific_reporting.services.report_context_service import (
    CollectedReportContext,
)


class TableGeneratorService:
    """Generates structured scientific tables directly from module source records."""

    def build_tables(self, ctx: CollectedReportContext) -> list[ReportTable]:
        tables: list[ReportTable] = []

        if ctx.hypotheses:
            rows = [
                [
                    h.hypothesis_id,
                    h.category.value,
                    f"{h.overall_score:.1f}",
                    h.review_status.value,
                    h.statement[:120],
                ]
                for h in ctx.hypotheses
            ]
            tables.append(
                ReportTable(
                    table_id="tbl_hypotheses",
                    title="Candidate Scientific Hypotheses",
                    columns=["Hypothesis ID", "Category", "Prioritization Score", "Review Status", "Statement"],
                    rows=rows,
                    source_references=[h.hypothesis_id for h in ctx.hypotheses],
                    notes=["Prioritization score is deterministic and not a probability of truth."],
                )
            )

        if ctx.math_analyses:
            rows = []
            for m in ctx.math_analyses:
                for k, v in m.numerical_results.items():
                    rows.append([m.analysis_id, k, f"{v:.6g}", m.status.value])
            if rows:
                tables.append(
                    ReportTable(
                        table_id="tbl_math_results",
                        title="Mathematical Analysis Numerical Outputs",
                        columns=["Analysis ID", "Quantity", "Computed Value", "Status"],
                        rows=rows,
                        source_references=[m.analysis_id for m in ctx.math_analyses],
                    )
                )

        if ctx.simulations:
            rows = []
            for s in ctx.simulations:
                for r in s.runs[:3]:
                    for summ in r.summaries:
                        rows.append(
                            [
                                s.simulation_id,
                                summ.variable,
                                summ.unit or "-",
                                f"{summ.min_value:.4g}",
                                f"{summ.max_value:.4g}",
                                f"{summ.final_value:.4g}",
                                s.validation_report.validation_status.value,
                            ]
                        )
            if rows:
                tables.append(
                    ReportTable(
                        table_id="tbl_simulation_summary",
                        title="Simulated Output Summaries (Computational Predictions Only)",
                        columns=["Simulation ID", "Variable", "Unit", "Min", "Max", "Final", "Verification Status"],
                        rows=rows,
                        source_references=[s.simulation_id for s in ctx.simulations],
                        notes=["All values are simulated predictions, not experimental observations."],
                    )
                )

        if ctx.validations:
            rows = []
            for v in ctx.validations:
                if v.assessment:
                    rows.append(
                        [
                            v.validation_id,
                            v.target_id,
                            v.assessment.overall_recommendation.value,
                            str(v.assessment.passed_count),
                            str(v.assessment.failed_count),
                            str(v.assessment.inconclusive_count),
                        ]
                    )
            if rows:
                tables.append(
                    ReportTable(
                        table_id="tbl_validation_summary",
                        title="Scientific Validation Assessment Summary",
                        columns=["Validation ID", "Target ID", "Recommendation", "Passed", "Failed", "Inconclusive"],
                        rows=rows,
                        source_references=[v.validation_id for v in ctx.validations],
                    )
                )
        return tables


class FigureGeneratorService:
    """Generates deterministic PNG (Pillow) and SVG charts from real simulation/math outputs."""

    def build_figures(self, ctx: CollectedReportContext) -> list[ReportFigure]:
        figures: list[ReportFigure] = []
        storage_dir = Path(get_reporting_config().storage_dir) / "figures"
        storage_dir.mkdir(parents=True, exist_ok=True)

        for sim in ctx.simulations:
            if not sim.runs:
                continue
            run = sim.runs[0]
            if not run.coordinates or not run.series:
                continue
            first_var = next(iter(run.series.keys()))
            y_vals = run.series[first_var]
            x_vals = run.coordinates[: len(y_vals)]
            if len(x_vals) < 2:
                continue

            fig_id = f"fig_{uuid.uuid4().hex[:8]}"
            title = f"Simulated Trajectory: {first_var} ({sim.model_name})"
            caption = (
                f"Simulated {first_var} vs coordinate using solver {sim.reproducibility.solver_method} "
                f"(Simulation ID: {sim.simulation_id}). Computational prediction only; not experimental data."
            )
            svg = self._render_line_svg(title, x_vals, y_vals, "t / step", first_var)
            img_name = f"{fig_id}.png"
            self._render_line_png(storage_dir / img_name, title, x_vals, y_vals)

            figures.append(
                ReportFigure(
                    figure_id=fig_id,
                    title=title,
                    caption=caption,
                    chart_type="line",
                    x_label="t / step",
                    y_label=first_var,
                    is_simulated_data=True,
                    series={first_var: y_vals},
                    x_values=x_vals,
                    source_reference=sim.simulation_id,
                    image_ref=img_name,
                    svg_content=svg,
                    limitations=["Generated from deterministic simulation output; not empirical measurements."],
                )
            )
        return figures

    @staticmethod
    def _render_line_svg(
        title: str,
        x_vals: list[float],
        y_vals: list[float],
        x_label: str,
        y_label: str,
    ) -> str:
        w, h, pad = 520, 280, 45
        x_min, x_max = min(x_vals), max(x_vals)
        y_min, y_max = min(y_vals), max(y_vals)
        dx = (x_max - x_min) or 1.0
        dy = (y_max - y_min) or 1.0

        pts: list[str] = []
        for xv, yv in zip(x_vals, y_vals, strict=True):
            px = pad + ((xv - x_min) / dx) * (w - 2 * pad)
            py = (h - pad) - ((yv - y_min) / dy) * (h - 2 * pad)
            pts.append(f"{px:.1f},{py:.1f}")

        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<rect width="100%" height="100%" fill="#ffffff" stroke="#e2e8f0"/>'
            f'<text x="{w // 2}" y="22" text-anchor="middle" font-size="13" font-family="sans-serif">{escape(title)}</text>'
            f'<line x1="{pad}" y1="{h - pad}" x2="{w - pad}" y2="{h - pad}" stroke="#334155" stroke-width="1.5"/>'
            f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{h - pad}" stroke="#334155" stroke-width="1.5"/>'
            f'<polyline fill="none" stroke="#2563eb" stroke-width="2" points="{" ".join(pts)}"/>'
            f'<text x="{w // 2}" y="{h - 10}" text-anchor="middle" font-size="11" font-family="sans-serif">{escape(x_label)}</text>'
            f'<text x="14" y="{h // 2}" text-anchor="middle" font-size="11" font-family="sans-serif" transform="rotate(-90 14,{h // 2})">{escape(y_label)}</text>'
            "</svg>"
        )

    @staticmethod
    def _render_line_png(
        out_path: Path,
        title: str,
        x_vals: list[float],
        y_vals: list[float],
    ) -> None:
        w, h, pad = 520, 280, 45
        img = Image.new("RGB", (w, h), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, w - 1, h - 1], outline=(226, 232, 240))
        draw.line([(pad, h - pad), (w - pad, h - pad)], fill=(51, 65, 85), width=2)
        draw.line([(pad, pad), (pad, h - pad)], fill=(51, 65, 85), width=2)
        draw.text((pad, 10), title[:60], fill=(15, 23, 42))

        x_min, x_max = min(x_vals), max(x_vals)
        y_min, y_max = min(y_vals), max(y_vals)
        dx = (x_max - x_min) or 1.0
        dy = (y_max - y_min) or 1.0
        pts = [
            (
                pad + ((xv - x_min) / dx) * (w - 2 * pad),
                (h - pad) - ((yv - y_min) / dy) * (h - 2 * pad),
            )
            for xv, yv in zip(x_vals, y_vals, strict=True)
        ]
        if len(pts) >= 2:
            draw.line(pts, fill=(37, 99, 235), width=2)
        img.save(out_path, format="PNG")
