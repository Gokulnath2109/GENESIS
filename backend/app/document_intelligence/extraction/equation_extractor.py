import re

from app.document_intelligence.schemas import DocumentPage, ExtractedEquation

_EQ_NUMBER_RE = re.compile(r"\((\d+[a-zA-Z]?)\)\s*$")
_MATH_OPERATORS_RE = re.compile(r"[=≈≤≥±∑∫∂∇→αβγΔλσμ]")
_SCI_NOTATION_RE = re.compile(r"\b\d+(?:\.\d+)?\s*[×x*]\s*10\^?[-+]?\d+\b")


def extract_equations_from_pages(pages: list[DocumentPage]) -> list[ExtractedEquation]:
    """
    Extracts text-based mathematical expressions and scientific notation lines.
    Never fabricates equations when expressions are image-only or incomplete.
    """
    equations: list[ExtractedEquation] = []

    for page in pages:
        lines = page.normalized_text.splitlines()
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if not stripped or len(stripped) > 180:
                continue

            has_math_op = bool(_MATH_OPERATORS_RE.search(stripped))
            has_eq_num = bool(_EQ_NUMBER_RE.search(stripped))
            has_sci_not = bool(_SCI_NOTATION_RE.search(stripped))

            if (has_math_op and ("=" in stripped or has_eq_num)) or (has_eq_num and len(stripped) < 100) or has_sci_not:
                eq_num_match = _EQ_NUMBER_RE.search(stripped)
                eq_num = eq_num_match.group(1) if eq_num_match else None
                expr = _EQ_NUMBER_RE.sub("", stripped).strip()

                context_parts = []
                if idx > 0 and lines[idx - 1].strip():
                    context_parts.append(lines[idx - 1].strip())
                if idx + 1 < len(lines) and lines[idx + 1].strip():
                    context_parts.append(lines[idx + 1].strip())

                # Detect replacement/garbled glyphs
                is_incomplete = "\ufffd" in expr or "?" * 3 in expr

                equations.append(
                    ExtractedEquation(
                        equation_id=f"EQ{len(equations) + 1:03d}",
                        page_number=page.page_number,
                        raw_expression=stripped,
                        normalized_expression=None if is_incomplete else expr,
                        equation_number=eq_num,
                        context_text=" ".join(context_parts)[:300] or None,
                        extraction_status="incomplete" if is_incomplete else "extracted",
                    )
                )

    return equations
