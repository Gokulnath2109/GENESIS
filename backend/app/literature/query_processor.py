import re

from app.literature.normalizer import normalize_doi
from app.literature.schemas import LiteratureSearchRequest, NormalizedQuery

_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "of",
    "on",
    "or",
    "the",
    "to",
    "what",
    "which",
    "with",
}
_DOI_INLINE_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)\b")


class LiteratureQueryProcessor:
    """Normalizes natural-language scientific queries without altering user intent."""

    def process(self, req: LiteratureSearchRequest) -> NormalizedQuery:
        raw = req.query.strip()
        doi = normalize_doi(req.doi)
        if not doi:
            inline_match = _DOI_INLINE_RE.search(raw)
            if inline_match:
                doi = normalize_doi(inline_match.group(1))

        cleaned = re.sub(r"\s+", " ", raw).strip()
        if req.keywords:
            extra_kws = [k.strip() for k in req.keywords if k.strip() and k.lower() not in cleaned.lower()]
            if extra_kws:
                cleaned = f"{cleaned} {' '.join(extra_kws)}"

        raw_tokens = re.findall(r"[a-z0-9-]+", cleaned.lower())
        tokens = list(dict.fromkeys(t for t in raw_tokens if len(t) > 1 and t not in _STOPWORDS))

        return NormalizedQuery(
            original_query=raw,
            cleaned_query=cleaned,
            tokens=tokens,
            doi=doi,
            authors=[a.strip() for a in req.authors if a.strip()],
            keywords=[k.strip() for k in req.keywords if k.strip()],
            year_from=req.year_from,
            year_to=req.year_to,
            open_access_only=req.open_access_only,
        )
