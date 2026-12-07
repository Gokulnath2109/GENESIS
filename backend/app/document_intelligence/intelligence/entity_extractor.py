import re

from app.document_intelligence.schemas import DocumentPage, ScientificEntity

_COMPOUND_RE = re.compile(r"\b(?:[A-Z][a-z]?\d*){2,}(?:O\d*|N\d*|S\d*|Cl\d*)?\b")
_MEASUREMENT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mS/cm|S/cm|eV|meV|nm|um|mm|mg/L|mol%?|wt%|kcal/mol|K|°C|%)\b"
)
_KNOWN_METHODS = (
    "DFT",
    "EIS",
    "XRD",
    "SEM",
    "TEM",
    "GUIDE-seq",
    "CHANGE-seq",
    "ATAC-seq",
    "CRISPR-Cas9",
    "BVSE",
    "XPS",
    "NMR",
    "ICP-OES",
)
_KNOWN_PROPERTIES = (
    "ionic conductivity",
    "grain-boundary resistance",
    "bandgap",
    "activation energy",
    "faradaic efficiency",
    "turnover frequency",
    "off-target cleavage",
    "thermal stability",
)


def extract_scientific_entities(
    document_id: str,
    pages: list[DocumentPage],
) -> list[ScientificEntity]:
    """Rule-based scientific entity extraction with page-level and offset provenance."""
    entities: list[ScientificEntity] = []
    seen: set[tuple[str, str, int]] = set()

    def add_entity(name: str, etype: str, page_num: int, text: str, start: int, end: int) -> None:
        key = (name.lower(), etype, page_num)
        if key in seen:
            return
        seen.add(key)
        ctx_start = max(0, start - 60)
        ctx_end = min(len(text), end + 60)
        passage = text[ctx_start:ctx_end].replace("\n", " ").strip()
        entities.append(
            ScientificEntity(
                entity_id=f"ENT{len(entities) + 1:04d}",
                entity_name=name,
                entity_type=etype,
                normalized_name=name.strip(),
                source_document=document_id,
                page_number=page_num,
                source_passage=passage,
                character_start=start,
                character_end=end,
                extraction_method="rule_based",
                extraction_status="extracted",
            )
        )

    for page in pages:
        text = page.normalized_text
        if not text:
            continue

        for m in _COMPOUND_RE.finditer(text):
            val = m.group(0)
            if len(val) >= 3 and any(ch.isdigit() for ch in val):
                add_entity(val, "chemical_compound", page.page_number, text, m.start(), m.end())

        for m in _MEASUREMENT_RE.finditer(text):
            add_entity(m.group(0), "measurement", page.page_number, text, m.start(), m.end())

        for method in _KNOWN_METHODS:
            for m in re.finditer(rf"\b{re.escape(method)}\b", text):
                add_entity(m.group(0), "method", page.page_number, text, m.start(), m.end())

        lower_text = text.lower()
        for prop in _KNOWN_PROPERTIES:
            idx = lower_text.find(prop)
            if idx != -1:
                add_entity(
                    text[idx : idx + len(prop)],
                    "property",
                    page.page_number,
                    text,
                    idx,
                    idx + len(prop),
                )

    return entities
