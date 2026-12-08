from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from pypdf import PdfReader

from app.scientific_reporting.config import get_reporting_config
from app.scientific_reporting.renderers import ReportRendererService
from app.scientific_reporting.schemas.enums import (
    CitationStyle,
    ContentBlockType,
    ExportFormat,
    ReportCategory,
    ReportValidationStatus,
)
from app.scientific_reporting.schemas.report import (
    CitationEntry,
    ContentBlock,
    ReportFigure,
    ReportSection,
    ReportTable,
    ScientificReportRecord,
)
from app.scientific_reporting.services.citation_service import CitationService
from app.scientific_reporting.services.report_context_service import (
    CollectedReportContext,
)
from app.scientific_reporting.services.report_validation_service import (
    ReportValidationService,
)
from app.scientific_reporting.services.table_and_figure_service import (
    FigureGeneratorService,
)
from app.scientific_simulation.schemas.model import (
    ModelCategory,
    ModelEquationSpec,
    SimulationModelSpec,
)
from app.scientific_simulation.schemas.simulation_result import (
    NumericalDiagnostics,
    ReproducibilityMetadata,
    SimulationJobRecord,
    SimulationRunRecord,
    SimulationStatus,
)


def test_citation_formatting_and_deduplication() -> None:
    svc = CitationService()
    c1 = CitationEntry(
        citation_key="smith2024",
        source_type="paper",
        source_id="10.1000/abc",
        title="Solid Electrolytes",
        authors=["Smith, J.", "Doe, A."],
        year=2024,
        doi="10.1000/abc",
        formatted_text="",
    )
    c1_dup = c1.model_copy(update={"citation_key": "smith2024_dup"})
    c_incomp = CitationEntry(
        citation_key="unknown1",
        source_type="paper",
        source_id="paper-99",
        title="Untitled",
        formatted_text="",
    )

    out_apa = svc.build_citations(CollectedReportContext(), [c1, c1_dup, c_incomp], CitationStyle.APA7)
    assert len(out_apa) == 2
    assert "doi:10.1000/abc" in out_apa[0].formatted_text
    assert out_apa[1].metadata_complete is False

    ieee = svc.format_citation(c1, style=CitationStyle.IEEE, index=1)
    assert ieee.startswith("[1]")
    harvard = svc.format_citation(c1, style=CitationStyle.HARVARD, index=1)
    assert "(2024)" in harvard


def test_figure_generation_and_all_five_renderers() -> None:
    sim = SimulationJobRecord(
        simulation_id="sim-fig-1",
        model_name="CoolingLaw",
        category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
        status=SimulationStatus.COMPLETED,
        model_snapshot=SimulationModelSpec(
            name="CoolingLaw",
            category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
            equations=[ModelEquationSpec(target="T", expression="-0.1*(T-298)")],
        ),
        runs=[
            SimulationRunRecord(
                run_id="r1",
                status=SimulationStatus.COMPLETED,
                coordinates=[0.0, 1.0, 2.0, 3.0],
                series={"T": [373.0, 365.8, 359.4, 353.6]},
                diagnostics=NumericalDiagnostics(method="rk4", converged=True),
            )
        ],
        reproducibility=ReproducibilityMetadata(model_hash="h1", solver_method="rk4"),
    )
    figs = FigureGeneratorService().build_figures(CollectedReportContext(simulations=(sim,)))
    assert len(figs) == 1
    fig: ReportFigure = figs[0]
    assert fig.is_simulated_data is True
    assert fig.svg_content is not None and "<polyline" in fig.svg_content
    assert fig.image_ref is not None

    report = ScientificReportRecord(
        report_id="rep_render_test",
        title="Thermal Cooling Report <script>alert(1)</script>",
        category=ReportCategory.SIMULATION_REPORT,
        template_id="tpl-simulation-v1",
        domain="physics",
        citations=[
            CitationEntry(
                citation_key="c1",
                source_type="paper",
                source_id="10.1000/test",
                title="Thermal Physics",
                authors=["Fourier, J."],
                year=2024,
                doi="10.1000/test",
                formatted_text="Fourier, J. (2024). Thermal Physics. doi:10.1000/test.",
            )
        ],
        tables=[
            ReportTable(
                table_id="t1",
                title="Summary",
                columns=["Var", "Final"],
                rows=[["T", "353.6"]],
            )
        ],
        figures=figs,
        sections=[
            ReportSection(
                section_id="s1",
                heading="Simulation Results",
                section_type="simulations",
                order=1,
                blocks=[
                    ContentBlock(block_id="b1", block_type=ContentBlockType.PARAGRAPH, text="Simulated cooling trajectory."),
                    ContentBlock(block_id="b2", block_type=ContentBlockType.EQUATION, text="ODE", equation_latex="dT/dt = -k*(T - T_env)"),
                    ContentBlock(block_id="b3", block_type=ContentBlockType.TABLE, table_id="t1"),
                    ContentBlock(block_id="b4", block_type=ContentBlockType.FIGURE, figure_id=fig.figure_id),
                ],
                citation_keys=["c1"],
            )
        ],
    )

    # Validation check
    val_res = ReportValidationService().validate(report)
    assert val_res.status == ReportValidationStatus.READY

    renderer = ReportRendererService()
    export_dir = Path(get_reporting_config().storage_dir) / "exports"

    # 1. Markdown
    exp_md = renderer.export(report, ExportFormat.MARKDOWN)
    md_text = (export_dir / exp_md.storage_key).read_text(encoding="utf-8")
    assert "dT/dt = -k*(T - T_env)" in md_text

    # 2. HTML (XSS escaped)
    exp_html = renderer.export(report, ExportFormat.HTML)
    html_text = (export_dir / exp_html.storage_key).read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_text

    # 3. PDF (text-searchable via pypdf)
    exp_pdf = renderer.export(report, ExportFormat.PDF)
    reader = PdfReader(str(export_dir / exp_pdf.storage_key))
    assert len(reader.pages) >= 1
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Simulation Results" in pdf_text

    # 4. DOCX (valid OOXML zip)
    exp_docx = renderer.export(report, ExportFormat.DOCX)
    with zipfile.ZipFile(export_dir / exp_docx.storage_key, "r") as zf:
        assert "word/document.xml" in zf.namelist()
        xml_root = ElementTree.fromstring(zf.read("word/document.xml"))
        assert xml_root.tag.endswith("document")

    # 5. JSON
    exp_json = renderer.export(report, ExportFormat.JSON)
    parsed = json.loads((export_dir / exp_json.storage_key).read_text(encoding="utf-8"))
    assert parsed["report_id"] == "rep_render_test"


def test_report_validator_catches_broken_citations_and_overclaims() -> None:
    bad_report = ScientificReportRecord(
        report_id="rep_bad",
        title="Overclaim Report",
        category=ReportCategory.HYPOTHESIS_DEVELOPMENT,
        template_id="tpl-hypothesis-v1",
        sections=[
            ReportSection(
                section_id="s1",
                heading="Conclusion",
                section_type="conclusion",
                order=1,
                blocks=[
                    ContentBlock(
                        block_id="b1",
                        block_type=ContentBlockType.PARAGRAPH,
                        text="This proves the hypothesis beyond all doubt.",
                    )
                ],
                citation_keys=["missing_key"],
            )
        ],
    )
    res = ReportValidationService().validate(bad_report)
    assert res.status == ReportValidationStatus.INVALID_CITATION
    assert any("missing_key" in i for i in res.issues)
    assert any("proves the hypothesis" in i for i in res.issues)
