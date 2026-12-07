import re
from pathlib import Path
from typing import Literal

import pdfplumber

from app.document_intelligence.schemas import BoundingBox, DocumentPage, ExtractedTable

_TABLE_CAPTION_RE = re.compile(r"^(Table\s+\d+[:.\-].*)$", re.IGNORECASE | re.MULTILINE)
_UNIT_RE = re.compile(r"\b(mS/cm|S/cm|eV|meV|nm|um|mm|mg/L|mol%?|wt%|kcal/mol|K|°C|%)\b")


def extract_tables_from_pdf(
    pdf_path: Path,
    pages: list[DocumentPage],
) -> tuple[list[ExtractedTable], list[str]]:
    """Extracts structured tables using pdfplumber while preserving empty cells and uncertainty."""
    tables: list[ExtractedTable] = []
    warnings: list[str] = []
    page_text_map = {p.page_number: p.normalized_text for p in pages}

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            try:
                found = page.find_tables() or []
            except Exception as exc:
                warnings.append(f"Table detection failed on page {page_num}: {exc}")
                continue

            captions = _TABLE_CAPTION_RE.findall(page_text_map.get(page_num, ""))

            for idx, tbl in enumerate(found):
                raw_rows = tbl.extract() or []
                if not raw_rows:
                    continue

                cleaned_rows = [
                    ["" if cell is None else str(cell).replace("\n", " ").strip() for cell in row]
                    for row in raw_rows
                ]
                col_count = max(len(r) for r in cleaned_rows)
                # Normalize ragged rows without inventing missing data
                normalized_rows = [r + [""] * (col_count - len(r)) for r in cleaned_rows]

                headers = normalized_rows[0] if normalized_rows else []
                data_rows = normalized_rows[1:] if len(normalized_rows) > 1 else []
                headers_inferred = all(h == "" for h in headers)

                empty_cells = sum(1 for r in data_rows for c in r if c == "")
                total_cells = max(len(data_rows) * col_count, 1)
                status: Literal["complete", "partial", "uncertain"] = (
                    "partial" if empty_cells / total_cells > 0.35 else "complete"
                )

                bbox_tuple = tbl.bbox
                bbox = (
                    BoundingBox(
                        x0=float(bbox_tuple[0]),
                        y0=float(bbox_tuple[1]),
                        x1=float(bbox_tuple[2]),
                        y1=float(bbox_tuple[3]),
                        page_number=page_num,
                    )
                    if bbox_tuple
                    else None
                )

                caption = captions[idx].strip() if idx < len(captions) else None
                units = sorted({m.group(1) for r in normalized_rows for c in r for m in _UNIT_RE.finditer(c)})

                tables.append(
                    ExtractedTable(
                        table_id=f"T{len(tables) + 1:03d}",
                        page_number=page_num,
                        caption=caption,
                        headers=headers,
                        headers_inferred=headers_inferred,
                        rows=data_rows,
                        row_count=len(data_rows),
                        column_count=col_count,
                        units=units,
                        bounding_box=bbox,
                        extraction_status=status,
                    )
                )

    return tables, warnings
