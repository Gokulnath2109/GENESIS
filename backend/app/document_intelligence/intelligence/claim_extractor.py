import re

from app.document_intelligence.schemas import (
    DocumentPage,
    DocumentSection,
    ScientificClaim,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

_CLAIM_SIGNALS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(no significant|did not|failed to|contradict|negative|no improvement)\b", re.IGNORECASE),
        "negative_finding",
    ),
    (
        re.compile(r"\b(limitation|limited by|remain[s]? challenging|cannot|drawback)\b", re.IGNORECASE),
        "limitation",
    ),
    (
        re.compile(r"\b(p\s*[<>=]\s*0\.\d+|±|\d+(?:\.\d+)?\s*(?:%|mS/cm|eV|fold))\b", re.IGNORECASE),
        "statistical_result",
    ),
    (
        re.compile(r"\b(we conclude|in conclusion|these results demonstrate|demonstrate that|confirms?)\b", re.IGNORECASE),
        "conclusion",
    ),
    (
        re.compile(r"\b(we observed|was observed|measured|exhibited|achieved|increased by|reduced by)\b", re.IGNORECASE),
        "finding",
    ),
]


def extract_scientific_claims(
    document_id: str,
    pages: list[DocumentPage],
    sections: list[DocumentSection],
) -> list[ScientificClaim]:
    """
    Heuristic scientific claim extractor linking every candidate claim
    to an exact passage on a specific page.
    """
    claims: list[ScientificClaim] = []

    def section_for_page(page_num: int) -> str | None:
        for sec in sections:
            if sec.page_start <= page_num <= sec.page_end and sec.normalized_section_type != "references":
                return sec.heading
        return None

    for page in pages:
        text = page.normalized_text
        if not text:
            continue
        sec_name = section_for_page(page.page_number)
        if sec_name and sec_name.lower().startswith("reference"):
            continue

        for sentence in _SENTENCE_SPLIT_RE.split(text):
            clean_sent = sentence.strip()
            if len(clean_sent) < 25 or len(clean_sent) > 500:
                continue

            matched_type: str | None = None
            for pattern, ctype in _CLAIM_SIGNALS:
                if pattern.search(clean_sent):
                    matched_type = ctype
                    break

            if not matched_type:
                continue

            start_idx = text.find(clean_sent)
            end_idx = start_idx + len(clean_sent) if start_idx != -1 else None

            claims.append(
                ScientificClaim(
                    claim_id=f"CLM{len(claims) + 1:04d}",
                    claim_text=clean_sent,
                    claim_type=matched_type,  # type: ignore[arg-type]
                    document_id=document_id,
                    supporting_passage=clean_sent,
                    page_number=page.page_number,
                    section_name=sec_name,
                    character_start=start_idx if start_idx != -1 else None,
                    character_end=end_idx,
                    extraction_method="heuristic",
                    validation_status="verified_quote" if start_idx != -1 else "unverified",
                )
            )

    return claims
