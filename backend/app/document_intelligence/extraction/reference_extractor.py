import re

from app.document_intelligence.schemas import DocumentSection, ExtractedReference

_REF_SPLIT_RE = re.compile(r"(?m)^(?:\[\d+\]|\d+\.)\s+")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
_DOI_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)\b")
_URL_RE = re.compile(r"(https?://[^\s\)]+)")


def extract_references_from_sections(sections: list[DocumentSection]) -> list[ExtractedReference]:
    """Parses the References/Bibliography section while preserving raw citation strings."""
    ref_sections = [s for s in sections if s.normalized_section_type == "references"]
    if not ref_sections:
        return []

    references: list[ExtractedReference] = []
    for sec in ref_sections:
        if _REF_SPLIT_RE.search(sec.content):
            chunks = [c.strip() for c in _REF_SPLIT_RE.split(sec.content) if c.strip()]
        else:
            chunks = [ln.strip() for ln in sec.content.splitlines() if len(ln.strip()) > 15]

        for chunk in chunks:
            doi_m = _DOI_RE.search(chunk)
            url_m = _URL_RE.search(chunk)
            year_m = _YEAR_RE.search(chunk)

            references.append(
                ExtractedReference(
                    reference_id=f"REF{len(references) + 1:03d}",
                    raw_text=chunk,
                    year=int(year_m.group(1)) if year_m else None,
                    doi=doi_m.group(1).rstrip(".,") if doi_m else None,
                    url=url_m.group(1).rstrip(".,") if url_m else None,
                    page_number=sec.page_start,
                )
            )

    return references
