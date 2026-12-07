import re
import unicodedata
from collections import Counter

_HYPHEN_BREAK_RE = re.compile(r"([A-Za-z])-\n([a-z])")
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_PAGE_NUMBER_LINE_RE = re.compile(r"^\s*(?:page\s+)?\d{1,4}(?:\s*/\s*\d{1,4})?\s*$", re.IGNORECASE)


def normalize_scientific_text(raw_text: str) -> str:
    """
    Normalizes whitespace, hyphenation, and Unicode while preserving
    scientific notation, Greek letters, and mathematical operators.
    """
    if not raw_text:
        return ""
    text = unicodedata.normalize("NFKC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned).strip()
    return cleaned


def detect_repeated_headers_footers(page_texts: list[str]) -> set[str]:
    """Detects lines repeated across >= 50% of pages (headers/footers) when >= 3 pages exist."""
    if len(page_texts) < 3:
        return set()
    first_lines: Counter[str] = Counter()
    last_lines: Counter[str] = Counter()
    for text in page_texts:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            continue
        first_lines[lines[0]] += 1
        last_lines[lines[-1]] += 1

    threshold = max(2, len(page_texts) // 2 + 1)
    repeated = {ln for ln, count in first_lines.items() if count >= threshold and len(ln) < 120}
    repeated |= {ln for ln, count in last_lines.items() if count >= threshold and len(ln) < 120}
    return repeated


def strip_headers_footers(text: str, repeated_lines: set[str]) -> str:
    kept: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped in repeated_lines or _PAGE_NUMBER_LINE_RE.match(stripped):
            continue
        kept.append(line)
    return "\n".join(kept).strip()
