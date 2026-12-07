from io import BytesIO

from pypdf import PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle


def build_synthetic_scientific_pdf() -> bytes:
    """Creates a multi-page synthetic scientific PDF with sections, table, equation, and references."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setTitle("Garnet Electrolyte Conductivity Study")
    c.setAuthor("Dr. Elena Vance, Prof. Alan Turing")
    c.setSubject("Materials Science")

    # Page 1
    y = 740
    lines_p1 = [
        "Garnet Electrolyte Conductivity Study",
        "Abstract",
        "We investigated Li7La3Zr2O12 solid electrolytes using DFT and EIS at 298 K.",
        "We observed that Ta-doped samples achieved 1.14 mS/cm ionic conductivity.",
        "1. Introduction",
        "Solid-state batteries require high ionic conductivity and dendrite suppression.",
        "2. Methodology",
        "Samples were characterized by XRD and EIS over 250 K to 350 K.",
        "sigma = sigma0 * exp(-Ea / kT) (1)",
    ]
    for ln in lines_p1:
        c.drawString(60, y, ln)
        y -= 22

    c.showPage()

    # Page 2: Results + Table + Limitations + References
    c.drawString(60, 740, "3. Results")
    c.drawString(60, 718, "Table 1: Ionic conductivity benchmarks at 298 K")
    tbl = Table(
        [
            ["Composition", "Conductivity (mS/cm)", "Notes"],
            ["LLZO-Ta0.5", "1.14", "Cubic phase"],
            ["LLZO-Undoped", "0.21", ""],
        ]
    )
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ]
        )
    )
    tbl.wrapOn(c, 400, 200)
    tbl.drawOn(c, 60, 620)

    c.drawString(60, 580, "4. Limitations")
    c.drawString(60, 558, "Air sensitivity remains a limitation for large-scale cell assembly.")
    c.drawString(60, 526, "5. Conclusions")
    c.drawString(60, 504, "These results demonstrate that Ta substitution stabilizes cubic LLZO.")
    c.drawString(60, 472, "References")
    c.drawString(
        60,
        450,
        "[1] Murugan et al. (2007) Fast lithium ion conduction in LLZO. doi:10.1002/anie.200701144",
    )
    c.showPage()
    c.save()
    return buf.getvalue()


def build_two_column_pdf() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    # Left column
    for idx in range(10):
        c.drawString(50, 740 - idx * 18, f"Left column line {idx + 1} with scientific text.")
    # Right column
    for idx in range(10):
        c.drawString(330, 740 - idx * 18, f"Right column line {idx + 1} with experimental data.")
    c.showPage()
    c.save()
    return buf.getvalue()


def build_blank_pdf() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.showPage()
    c.save()
    return buf.getvalue()


def build_encrypted_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("secret-password")
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()
