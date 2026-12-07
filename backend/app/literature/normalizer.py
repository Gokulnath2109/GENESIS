import hashlib
import html
import re
from typing import Any

from app.literature.schemas import Paper

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]")


def normalize_doi(raw_doi: str | None) -> str | None:
    if not raw_doi:
        return None
    cleaned = raw_doi.strip()
    for prefix in (
        "https://doi.org/",
        "http://doi.org/",
        "https://dx.doi.org/",
        "http://dx.doi.org/",
        "doi:",
        "DOI:",
    ):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    cleaned = cleaned.strip().lower()
    return cleaned or None


def normalize_arxiv_id(raw_id: str | None) -> str | None:
    if not raw_id:
        return None
    cleaned = raw_id.strip()
    for prefix in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "arXiv:", "arxiv:"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    # Strip version suffix like v1/v2 for canonical matching
    cleaned = re.sub(r"v\d+$", "", cleaned.strip())
    return cleaned or None


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    cleaned = _WS_RE.sub(" ", html.unescape(title)).strip()
    return cleaned


def canonical_title_key(title: str) -> str:
    lowered = _NON_ALNUM_RE.sub(" ", title.lower())
    return _WS_RE.sub(" ", lowered).strip()


def clean_html_abstract(raw_abstract: str | None) -> str | None:
    if not raw_abstract:
        return None
    no_tags = _TAG_RE.sub(" ", html.unescape(raw_abstract))
    cleaned = _WS_RE.sub(" ", no_tags).strip()
    return cleaned or None


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str | None:
    if not inverted_index:
        return None
    positions: dict[int, str] = {}
    for word, idxs in inverted_index.items():
        for idx in idxs:
            positions[idx] = word
    if not positions:
        return None
    max_idx = max(positions.keys())
    words = [positions.get(i, "") for i in range(max_idx + 1)]
    text = _WS_RE.sub(" ", " ".join(words)).strip()
    return text or None


def compute_stable_paper_id(
    *,
    doi: str | None = None,
    arxiv_id: str | None = None,
    title: str = "",
    year: int | None = None,
) -> str:
    if doi:
        return f"doi:{doi}"
    if arxiv_id:
        return f"arxiv:{arxiv_id}"
    seed = f"{canonical_title_key(title)}|{year or ''}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
    return f"paper:{digest}"


def normalize_paper(paper: Paper) -> Paper:
    doi = normalize_doi(paper.doi)
    arxiv_id = normalize_arxiv_id(paper.arxiv_id)
    title = normalize_title(paper.title)
    abstract = clean_html_abstract(paper.abstract)
    stable_id = compute_stable_paper_id(
        doi=doi,
        arxiv_id=arxiv_id,
        title=title,
        year=paper.publication_year,
    )
    return paper.model_copy(
        update={
            "paper_id": stable_id,
            "doi": doi,
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": abstract,
        }
    )


def extract_year_from_date(date_str: str | None) -> int | None:
    if not date_str:
        return None
    match = re.match(r"(\d{4})", date_str.strip())
    if match:
        return int(match.group(1))
    return None


def safe_str(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s or None
