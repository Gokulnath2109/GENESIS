import re
from pathlib import Path

import pdfplumber
from pypdf import PdfReader

from app.document_intelligence.intake.storage import LocalDocumentStorage
from app.document_intelligence.schemas import BoundingBox, DocumentPage, ExtractedFigure

_FIG_CAPTION_RE = re.compile(r"^((?:Figure|Fig\.?)\s+\d+[:.\-].*)$", re.IGNORECASE | re.MULTILINE)


def extract_figures_from_pdf(
    document_id: str,
    pdf_path: Path,
    pages: list[DocumentPage],
    storage: LocalDocumentStorage,
) -> tuple[list[ExtractedFigure], list[str]]:
    """Identifies embedded PDF images, associates captions, and saves extractable image assets."""
    figures: list[ExtractedFigure] = []
    warnings: list[str] = []
    page_text_map = {p.page_number: p.normalized_text for p in pages}

    reader = PdfReader(str(pdf_path))

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            captions = _FIG_CAPTION_RE.findall(page_text_map.get(page_num, ""))
            pdf_images = page.images or []
            pypdf_images = list(reader.pages[page_num - 1].images) if page_num - 1 < len(reader.pages) else []

            count = max(len(pdf_images), len(pypdf_images))
            for idx in range(count):
                fig_id = f"F{len(figures) + 1:03d}"
                fig_warnings: list[str] = []
                bbox: BoundingBox | None = None

                if idx < len(pdf_images):
                    im = pdf_images[idx]
                    bbox = BoundingBox(
                        x0=float(im.get("x0", 0.0)),
                        y0=float(im.get("top", 0.0)),
                        x1=float(im.get("x1", 0.0)),
                        y1=float(im.get("bottom", 0.0)),
                        page_number=page_num,
                    )

                asset_ref: str | None = None
                if idx < len(pypdf_images):
                    try:
                        img_file = pypdf_images[idx]
                        ext = Path(img_file.name).suffix.lstrip(".") or "png"
                        asset_ref = storage.save_figure_asset(document_id, fig_id, ext, img_file.data)
                    except Exception as exc:
                        fig_warnings.append(f"Image binary extraction incomplete: {exc}")
                else:
                    fig_warnings.append("Image bounding box detected; embedded stream not directly extractable.")

                caption = captions[idx].strip() if idx < len(captions) else None
                figures.append(
                    ExtractedFigure(
                        figure_id=fig_id,
                        document_id=document_id,
                        page_number=page_num,
                        caption=caption,
                        asset_reference=asset_ref,
                        bounding_box=bbox,
                        extraction_method="pdfplumber+pypdf",
                        warnings=fig_warnings,
                    )
                )

    return figures, warnings
