from difflib import SequenceMatcher

from app.literature.normalizer import canonical_title_key
from app.literature.schemas import Paper


def _author_surnames(paper: Paper) -> set[str]:
    surnames: set[str] = set()
    for a in paper.authors:
        parts = a.name.strip().lower().split()
        if parts:
            surnames.add(parts[-1])
    return surnames


def _merge_papers(primary: Paper, incoming: Paper) -> Paper:
    merged_providers = list(dict.fromkeys([*primary.source_providers, *incoming.source_providers]))
    merged_record_ids = {**primary.provider_record_ids, **incoming.provider_record_ids}
    merged_keywords = list(dict.fromkeys([*primary.keywords, *incoming.keywords]))[:12]

    citation_count = primary.citation_count
    if incoming.citation_count is not None:
        citation_count = (
            max(citation_count, incoming.citation_count)
            if citation_count is not None
            else incoming.citation_count
        )

    return primary.model_copy(
        update={
            "abstract": primary.abstract or incoming.abstract,
            "authors": primary.authors or incoming.authors,
            "publication_year": primary.publication_year or incoming.publication_year,
            "publication_date": primary.publication_date or incoming.publication_date,
            "doi": primary.doi or incoming.doi,
            "arxiv_id": primary.arxiv_id or incoming.arxiv_id,
            "openalex_id": primary.openalex_id or incoming.openalex_id,
            "semantic_scholar_id": primary.semantic_scholar_id or incoming.semantic_scholar_id,
            "venue": primary.venue or incoming.venue,
            "publisher": primary.publisher or incoming.publisher,
            "paper_url": primary.paper_url or incoming.paper_url,
            "pdf_url": primary.pdf_url or incoming.pdf_url,
            "citation_count": citation_count,
            "is_open_access": (
                primary.is_open_access if primary.is_open_access is not None else incoming.is_open_access
            ),
            "license": primary.license or incoming.license,
            "source_providers": merged_providers,
            "provider_record_ids": merged_record_ids,
            "keywords": merged_keywords,
        }
    )


def _is_conservative_title_match(a: Paper, b: Paper) -> bool:
    key_a = canonical_title_key(a.title)
    key_b = canonical_title_key(b.title)
    if not key_a or not key_b:
        return False

    if key_a == key_b:
        # Exact normalized title match, verify year doesn't sharply conflict
        if a.publication_year and b.publication_year and abs(a.publication_year - b.publication_year) > 1:
            return False
        return True

    ratio = SequenceMatcher(None, key_a, key_b).ratio()
    if ratio < 0.94:
        return False

    # Conservative guard: require matching year AND at least one shared author surname
    if a.publication_year != b.publication_year:
        return False
    surnames_a = _author_surnames(a)
    surnames_b = _author_surnames(b)
    return bool(surnames_a and surnames_b and (surnames_a & surnames_b))


def deduplicate_papers(papers: list[Paper]) -> list[Paper]:
    """
    Multi-stage conservative deduplication:
      1. DOI match
      2. arXiv ID match
      3. Provider ID match (OpenAlex / Semantic Scholar)
      4. Conservative normalized title + year/author verification
    """
    unique: list[Paper] = []
    doi_idx: dict[str, int] = {}
    arxiv_idx: dict[str, int] = {}
    oa_idx: dict[str, int] = {}
    s2_idx: dict[str, int] = {}

    for paper in papers:
        match_pos: int | None = None

        if paper.doi and paper.doi in doi_idx:
            match_pos = doi_idx[paper.doi]
        elif paper.arxiv_id and paper.arxiv_id in arxiv_idx:
            match_pos = arxiv_idx[paper.arxiv_id]
        elif paper.openalex_id and paper.openalex_id in oa_idx:
            match_pos = oa_idx[paper.openalex_id]
        elif paper.semantic_scholar_id and paper.semantic_scholar_id in s2_idx:
            match_pos = s2_idx[paper.semantic_scholar_id]
        else:
            for idx, existing in enumerate(unique):
                if _is_conservative_title_match(existing, paper):
                    match_pos = idx
                    break

        if match_pos is not None:
            merged = _merge_papers(unique[match_pos], paper)
            unique[match_pos] = merged
            target_idx = match_pos
        else:
            unique.append(paper)
            target_idx = len(unique) - 1
            merged = paper

        if merged.doi:
            doi_idx[merged.doi] = target_idx
        if merged.arxiv_id:
            arxiv_idx[merged.arxiv_id] = target_idx
        if merged.openalex_id:
            oa_idx[merged.openalex_id] = target_idx
        if merged.semantic_scholar_id:
            s2_idx[merged.semantic_scholar_id] = target_idx

    return unique
