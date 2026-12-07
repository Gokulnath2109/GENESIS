import re

from app.document_intelligence.schemas import (
    DocumentPage,
    DocumentParagraph,
    DocumentSection,
)

_SECTION_ALIASES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(?:\d+\.?\s*)?abstract\b", re.IGNORECASE), "abstract"),
    (re.compile(r"^(?:\d+\.?\s*)?keywords?\b", re.IGNORECASE), "keywords"),
    (re.compile(r"^(?:\d+\.?\s*)?introduction\b", re.IGNORECASE), "introduction"),
    (re.compile(r"^(?:\d+\.?\s*)?background\b", re.IGNORECASE), "background"),
    (re.compile(r"^(?:\d+\.?\s*)?related\s+work\b", re.IGNORECASE), "related_work"),
    (re.compile(r"^(?:\d+\.?\s*)?literature\s+review\b", re.IGNORECASE), "literature_review"),
    (
        re.compile(r"^(?:\d+\.?\s*)?(?:materials?\s+and\s+methods?|methodology|methods?)\b", re.IGNORECASE),
        "methodology",
    ),
    (re.compile(r"^(?:\d+\.?\s*)?experimental\s+(?:setup|section|details)\b", re.IGNORECASE), "experimental_setup"),
    (re.compile(r"^(?:\d+\.?\s*)?results?\s+and\s+discussion\b", re.IGNORECASE), "results_and_discussion"),
    (re.compile(r"^(?:\d+\.?\s*)?results?\b", re.IGNORECASE), "results"),
    (re.compile(r"^(?:\d+\.?\s*)?discussion\b", re.IGNORECASE), "discussion"),
    (re.compile(r"^(?:\d+\.?\s*)?conclusions?\b", re.IGNORECASE), "conclusion"),
    (re.compile(r"^(?:\d+\.?\s*)?future\s+work\b", re.IGNORECASE), "future_work"),
    (re.compile(r"^(?:\d+\.?\s*)?acknowledgements?\b", re.IGNORECASE), "acknowledgements"),
    (re.compile(r"^(?:\d+\.?\s*)?(?:references|bibliography)\b", re.IGNORECASE), "references"),
]

_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+([A-Z][A-Za-z0-9\s,:/\-]{2,80})$")


def _classify_heading(line: str) -> tuple[bool, str, int]:
    stripped = line.strip()
    if not stripped or len(stripped) > 100 or stripped.endswith("."):
        return False, "unknown", 1

    for pattern, normalized in _SECTION_ALIASES:
        if pattern.match(stripped):
            level = 2 if "." in stripped.split()[0] else 1
            return True, normalized, level

    num_match = _NUMBERED_HEADING_RE.match(stripped)
    if num_match:
        num_prefix = num_match.group(1)
        level = num_prefix.count(".") + 1
        return True, "unknown", level

    return False, "unknown", 1


def extract_sections_and_paragraphs(
    document_id: str,
    pages: list[DocumentPage],
) -> tuple[list[DocumentSection], list[DocumentParagraph]]:
    """
    Identifies scientific sections, subsections, and paragraphs with page-level
    and character-offset provenance.
    """
    sections: list[DocumentSection] = []
    paragraphs: list[DocumentParagraph] = []

    current_heading = "Preamble"
    current_type = "preamble"
    current_level = 1
    current_page_start = 1
    current_page_end = 1
    buffer_lines: list[tuple[int, str]] = []

    def flush_section() -> None:
        nonlocal sections, paragraphs
        if not buffer_lines:
            return
        sec_idx = len(sections) + 1
        sec_id = f"sec-{sec_idx:03d}"
        full_content = "\n".join(ln for _, ln in buffer_lines).strip()
        if not full_content:
            return
        sections.append(
            DocumentSection(
                section_id=sec_id,
                document_id=document_id,
                heading=current_heading,
                normalized_section_type=current_type,
                level=current_level,
                page_start=current_page_start,
                page_end=current_page_end,
                content=full_content,
            )
        )

        # Split buffer into paragraphs per page
        cursor = 0
        for p_num, line_block in _group_paragraphs(buffer_lines):
            p_idx = len(paragraphs) + 1
            start_off = full_content.find(line_block, cursor)
            if start_off == -1:
                start_off = cursor
            end_off = start_off + len(line_block)
            cursor = end_off
            paragraphs.append(
                DocumentParagraph(
                    paragraph_id=f"par-{p_idx:04d}",
                    section_id=sec_id,
                    page_number=p_num,
                    text=line_block,
                    character_start=start_off,
                    character_end=end_off,
                )
            )

    for page in pages:
        for line in page.normalized_text.splitlines():
            is_heading, norm_type, level = _classify_heading(line)
            if is_heading:
                flush_section()
                current_heading = line.strip()
                current_type = norm_type
                current_level = level
                current_page_start = page.page_number
                current_page_end = page.page_number
                buffer_lines = []
            else:
                if not buffer_lines:
                    current_page_start = page.page_number
                current_page_end = page.page_number
                buffer_lines.append((page.page_number, line))

    flush_section()
    return sections, paragraphs


def _group_paragraphs(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    grouped: list[tuple[int, str]] = []
    acc: list[str] = []
    acc_page = lines[0][0] if lines else 1

    for page_num, line in lines:
        if not line.strip():
            if acc:
                grouped.append((acc_page, " ".join(acc).strip()))
                acc = []
        else:
            if not acc:
                acc_page = page_num
            acc.append(line.strip())

    if acc:
        grouped.append((acc_page, " ".join(acc).strip()))
    return grouped
