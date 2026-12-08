from __future__ import annotations

import html
import io
import re
import uuid
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    Image as RLImage,
)
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from reportlab.platypus import (
    Table as RLTable,
)

from app.scientific_reporting.config import get_reporting_config
from app.scientific_reporting.exceptions import (
    ExportSizeLimitExceededError,
    ReportRenderingError,
    UnsupportedExportFormatError,
)
from app.scientific_reporting.schemas.enums import ContentBlockType, ExportFormat
from app.scientific_reporting.schemas.report import (
    ExportRecord,
    ReportFigure,
    ReportTable,
    ScientificReportRecord,
)


def _sanitize_filename(raw: str | None, fallback: str) -> str:
    if not raw:
        return fallback
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", raw.strip())
    return cleaned[:64] or fallback


class ReportRendererService:
    """Renders ScientificReportRecord into Markdown, HTML, PDF, DOCX, and JSON safely."""

    _MIME_MAP = {
        ExportFormat.MARKDOWN: ("md", "text/markdown; charset=utf-8"),
        ExportFormat.HTML: ("html", "text/html; charset=utf-8"),
        ExportFormat.PDF: ("pdf", "application/pdf"),
        ExportFormat.DOCX: (
            "docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        ExportFormat.JSON: ("json", "application/json; charset=utf-8"),
    }

    def export(
        self,
        report: ScientificReportRecord,
        fmt: ExportFormat,
        filename_prefix: str | None = None,
    ) -> ExportRecord:
        if fmt not in self._MIME_MAP:
            raise UnsupportedExportFormatError(f"Unsupported export format '{fmt}'.")

        ext, mime = self._MIME_MAP[fmt]
        if fmt == ExportFormat.MARKDOWN:
            data = self.render_markdown(report).encode("utf-8")
        elif fmt == ExportFormat.HTML:
            data = self.render_html(report).encode("utf-8")
        elif fmt == ExportFormat.PDF:
            data = self.render_pdf(report)
        elif fmt == ExportFormat.DOCX:
            data = self.render_docx(report)
        else:
            data = report.model_dump_json(indent=2).encode("utf-8")

        cfg = get_reporting_config()
        if len(data) > cfg.max_export_bytes:
            raise ExportSizeLimitExceededError(
                f"Exported file size ({len(data)} bytes) exceeds limit ({cfg.max_export_bytes})."
            )

        export_id = f"exp_{uuid.uuid4().hex[:10]}"
        safe_prefix = _sanitize_filename(filename_prefix, report.report_id)
        public_filename = f"{safe_prefix}_v{report.version}.{ext}"
        storage_key = f"{export_id}.{ext}"

        out_dir = Path(cfg.storage_dir) / "exports"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / storage_key
        out_path.write_bytes(data)

        if not out_path.exists() or out_path.stat().st_size == 0:
            raise ReportRenderingError("Exported file verification failed.")

        return ExportRecord(
            export_id=export_id,
            format=fmt,
            filename=public_filename,
            mime_type=mime,
            size_bytes=len(data),
            storage_key=storage_key,
        )

    def render_markdown(self, report: ScientificReportRecord) -> str:
        tables = {t.table_id: t for t in report.tables}
        figures = {f.figure_id: f for f in report.figures}
        lines: list[str] = [
            f"# {report.title}",
            "",
            f"- **Report ID**: `{report.report_id}` (v{report.version})",
            f"- **Category**: `{report.category.value}`",
            f"- **Domain**: {report.domain}",
            f"- **Citation Style**: {report.citation_style.value}",
            "",
        ]
        for sec in report.sections:
            lines.append(f"## {sec.order}. {sec.heading}")
            lines.append("")
            for blk in sec.blocks:
                if blk.block_type == ContentBlockType.PARAGRAPH and blk.text:
                    lines.extend([blk.text, ""])
                elif blk.block_type == ContentBlockType.CALLOUT and blk.text:
                    lines.extend([f"> **Note:** {blk.text}", ""])
                elif blk.block_type == ContentBlockType.EQUATION and blk.equation_latex:
                    lines.extend([f"**{blk.text or 'Equation'}:**", "", "$$", blk.equation_latex, "$$", ""])
                elif blk.block_type == ContentBlockType.BULLET_LIST:
                    for item in blk.items:
                        lines.append(f"- {item}")
                    lines.append("")
                elif blk.block_type == ContentBlockType.NUMBERED_LIST:
                    for idx, item in enumerate(blk.items, start=1):
                        lines.append(f"{idx}. {item}")
                    lines.append("")
                elif blk.block_type == ContentBlockType.TABLE and blk.table_id in tables:
                    lines.extend(self._md_table(tables[blk.table_id]))
                elif blk.block_type == ContentBlockType.FIGURE and blk.figure_id in figures:
                    fig = figures[blk.figure_id]
                    lines.extend([f"**Figure ({fig.figure_id}):** {fig.title}", f"*{fig.caption}*", ""])
        return "\n".join(lines)

    def render_html(self, report: ScientificReportRecord) -> str:
        tables = {t.table_id: t for t in report.tables}
        figures = {f.figure_id: f for f in report.figures}
        toc_items = "".join(
            f'<li><a href="#{html.escape(s.section_id)}">{s.order}. {html.escape(s.heading)}</a></li>'
            for s in report.sections
        )
        body_parts: list[str] = []
        for sec in report.sections:
            sec_html = [f'<section id="{html.escape(sec.section_id)}"><h2>{sec.order}. {html.escape(sec.heading)}</h2>']
            for blk in sec.blocks:
                if blk.block_type == ContentBlockType.PARAGRAPH and blk.text:
                    sec_html.append(f"<p>{html.escape(blk.text)}</p>")
                elif blk.block_type == ContentBlockType.CALLOUT and blk.text:
                    sec_html.append(f'<blockquote class="callout">{html.escape(blk.text)}</blockquote>')
                elif blk.block_type == ContentBlockType.EQUATION and blk.equation_latex:
                    sec_html.append(
                        f'<div class="equation"><strong>{html.escape(blk.text or "Equation")}:</strong> '
                        f'<code>{html.escape(blk.equation_latex)}</code></div>'
                    )
                elif blk.block_type == ContentBlockType.BULLET_LIST:
                    lis = "".join(f"<li>{html.escape(i)}</li>" for i in blk.items)
                    sec_html.append(f"<ul>{lis}</ul>")
                elif blk.block_type == ContentBlockType.NUMBERED_LIST:
                    lis = "".join(f"<li>{html.escape(i)}</li>" for i in blk.items)
                    sec_html.append(f"<ol>{lis}</ol>")
                elif blk.block_type == ContentBlockType.TABLE and blk.table_id in tables:
                    sec_html.append(self._html_table(tables[blk.table_id]))
                elif blk.block_type == ContentBlockType.FIGURE and blk.figure_id in figures:
                    fig = figures[blk.figure_id]
                    sec_html.append(
                        f'<figure>{fig.svg_content or ""}<figcaption>{html.escape(fig.caption)}</figcaption></figure>'
                    )
            sec_html.append("</section>")
            body_parts.append("".join(sec_html))

        return (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'/>"
            f"<title>{html.escape(report.title)}</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#0f172a;line-height:1.6}"
            "table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:left}"
            "th{background:#f1f5f9}.callout{border-left:4px solid #2563eb;padding:.5rem 1rem;background:#f8fafc}</style></head>"
            f"<body><h1>{html.escape(report.title)}</h1>"
            f"<p><strong>Report ID:</strong> {html.escape(report.report_id)} | <strong>Version:</strong> {report.version}</p>"
            f"<nav><h3>Contents</h3><ul>{toc_items}</ul></nav>"
            f"{''.join(body_parts)}</body></html>"
        )

    def render_pdf(self, report: ScientificReportRecord) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=LETTER, title=report.title)
        styles = getSampleStyleSheet()
        story: list[object] = [
            Paragraph(html.escape(report.title), styles["Title"]),
            Paragraph(
                html.escape(f"Report ID: {report.report_id} | Version: {report.version} | Category: {report.category.value}"),
                styles["Normal"],
            ),
            Spacer(1, 12),
        ]
        tables = {t.table_id: t for t in report.tables}
        figures = {f.figure_id: f for f in report.figures}
        fig_dir = Path(get_reporting_config().storage_dir) / "figures"

        for sec in report.sections:
            story.append(Paragraph(html.escape(f"{sec.order}. {sec.heading}"), styles["Heading2"]))
            for blk in sec.blocks:
                if blk.block_type in (ContentBlockType.PARAGRAPH, ContentBlockType.CALLOUT) and blk.text:
                    story.append(Paragraph(html.escape(blk.text), styles["Normal"]))
                    story.append(Spacer(1, 6))
                elif blk.block_type == ContentBlockType.EQUATION and blk.equation_latex:
                    story.append(
                        Paragraph(html.escape(f"{blk.text or 'Eq'}: {blk.equation_latex}"), styles["Code"])
                    )
                elif blk.block_type in (ContentBlockType.BULLET_LIST, ContentBlockType.NUMBERED_LIST):
                    for idx, item in enumerate(blk.items, start=1):
                        prefix = f"{idx}. " if blk.block_type == ContentBlockType.NUMBERED_LIST else "- "
                        story.append(Paragraph(html.escape(prefix + item), styles["Normal"]))
                elif blk.block_type == ContentBlockType.TABLE and blk.table_id in tables:
                    tbl = tables[blk.table_id]
                    data = [tbl.columns, *tbl.rows] if tbl.columns else tbl.rows
                    if data:
                        rl_tbl = RLTable(data, repeatRows=1)
                        rl_tbl.setStyle(
                            TableStyle(
                                [
                                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                                ]
                            )
                        )
                        story.append(rl_tbl)
                        story.append(Spacer(1, 8))
                elif blk.block_type == ContentBlockType.FIGURE and blk.figure_id in figures:
                    fig: ReportFigure = figures[blk.figure_id]
                    if fig.image_ref:
                        img_path = fig_dir / Path(fig.image_ref).name
                        if img_path.exists():
                            story.append(RLImage(str(img_path), width=420, height=226))
                    story.append(Paragraph(html.escape(fig.caption), styles["Italic"]))
            story.append(Spacer(1, 10))

        doc.build(story)
        return buf.getvalue()

    def render_docx(self, report: ScientificReportRecord) -> bytes:
        tables = {t.table_id: t for t in report.tables}
        body_xml: list[str] = [
            f"<w:p><w:pPr><w:pStyle w:val='Title'/></w:pPr><w:r><w:t>{xml_escape(report.title)}</w:t></w:r></w:p>",
            f"<w:p><w:r><w:t>{xml_escape(f'Report ID: {report.report_id} | Version: {report.version}')}</w:t></w:r></w:p>",
        ]
        for sec in report.sections:
            body_xml.append(
                f"<w:p><w:pPr><w:pStyle w:val='Heading1'/></w:pPr><w:r><w:t>{xml_escape(f'{sec.order}. {sec.heading}')}</w:t></w:r></w:p>"
            )
            for blk in sec.blocks:
                if blk.block_type in (ContentBlockType.PARAGRAPH, ContentBlockType.CALLOUT) and blk.text:
                    body_xml.append(f"<w:p><w:r><w:t>{xml_escape(blk.text)}</w:t></w:r></w:p>")
                elif blk.block_type == ContentBlockType.EQUATION and blk.equation_latex:
                    eq_label = blk.text or "Equation"
                    body_xml.append(
                        f"<w:p><w:r><w:t>{xml_escape(f'{eq_label}: {blk.equation_latex}')}</w:t></w:r></w:p>"
                    )
                elif blk.block_type in (ContentBlockType.BULLET_LIST, ContentBlockType.NUMBERED_LIST):
                    for idx, item in enumerate(blk.items, start=1):
                        prefix = f"{idx}. " if blk.block_type == ContentBlockType.NUMBERED_LIST else "• "
                        body_xml.append(f"<w:p><w:r><w:t>{xml_escape(prefix + item)}</w:t></w:r></w:p>")
                elif blk.block_type == ContentBlockType.TABLE and blk.table_id in tables:
                    tbl = tables[blk.table_id]
                    rows_xml = []
                    for row in [tbl.columns, *tbl.rows]:
                        cells = "".join(
                            f"<w:tc><w:p><w:r><w:t>{xml_escape(str(cell))}</w:t></w:r></w:p></w:tc>"
                            for cell in row
                        )
                        rows_xml.append(f"<w:tr>{cells}</w:tr>")
                    body_xml.append(f"<w:tbl>{''.join(rows_xml)}</w:tbl>")

        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{''.join(body_xml)}<w:sectPr/></w:body></w:document>"
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>"
        )
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>"
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", rels)
            zf.writestr("word/document.xml", document_xml)
        return buf.getvalue()

    @staticmethod
    def _md_table(tbl: ReportTable) -> list[str]:
        if not tbl.columns:
            return []
        out = [
            f"**Table ({tbl.table_id}):** {tbl.title}",
            "",
            "| " + " | ".join(tbl.columns) + " |",
            "| " + " | ".join("---" for _ in tbl.columns) + " |",
        ]
        for r in tbl.rows:
            out.append("| " + " | ".join(str(c).replace("\n", " ") for c in r) + " |")
        out.append("")
        return out

    @staticmethod
    def _html_table(tbl: ReportTable) -> str:
        if not tbl.columns:
            return ""
        ths = "".join(f"<th>{html.escape(c)}</th>" for c in tbl.columns)
        trs = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in r) + "</tr>"
            for r in tbl.rows
        )
        return f"<div><strong>{html.escape(tbl.title)}</strong><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table></div>"
