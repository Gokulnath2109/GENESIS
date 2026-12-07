import math
from datetime import UTC, datetime
from typing import Literal

from app.literature.schemas import NormalizedQuery, Paper, RankingBreakdown


def score_paper(paper: Paper, query: NormalizedQuery) -> RankingBreakdown:
    tokens = set(query.tokens)
    title_lower = paper.title.lower()
    abstract_lower = (paper.abstract or "").lower()
    paper_keywords = {k.lower() for k in paper.keywords}

    title_hits = sum(1 for t in tokens if t in title_lower)
    abstract_hits = sum(1 for t in tokens if t in abstract_lower)
    token_count = max(len(tokens), 1)

    title_relevance = round(min(title_hits / token_count, 1.0) * 0.40, 4)
    abstract_relevance = round(min(abstract_hits / token_count, 1.0) * 0.25, 4)
    query_relevance = round(title_relevance + abstract_relevance, 4)

    query_kws = {k.lower() for k in query.keywords} | tokens
    kw_hits = sum(1 for k in query_kws if any(k in pk for pk in paper_keywords))
    keyword_overlap = round(min(kw_hits / max(len(query_kws), 1), 1.0) * 0.12, 4)

    current_year = datetime.now(UTC).year
    recency_score = 0.0
    if paper.publication_year:
        age = max(current_year - paper.publication_year, 0)
        recency_score = round(max(0.0, 1.0 - (age / 15.0)) * 0.10, 4)

    citation_score = 0.0
    if paper.citation_count and paper.citation_count > 0:
        citation_score = round(min(math.log10(paper.citation_count + 1) / 3.0, 1.0) * 0.08, 4)

    open_access_bonus = 0.05 if paper.is_open_access else 0.0
    total = round(
        query_relevance + keyword_overlap + recency_score + citation_score + open_access_bonus,
        4,
    )

    reasons: list[str] = []
    if title_hits:
        reasons.append(f"Title matches {title_hits}/{token_count} query terms")
    if abstract_hits:
        reasons.append(f"Abstract matches {abstract_hits}/{token_count} query terms")
    if paper.is_open_access:
        reasons.append("Open-access full text available")
    if paper.citation_count:
        reasons.append(f"{paper.citation_count} citations recorded")

    return RankingBreakdown(
        query_relevance=query_relevance,
        title_relevance=title_relevance,
        abstract_relevance=abstract_relevance,
        keyword_overlap=keyword_overlap,
        recency_score=recency_score,
        citation_score=citation_score,
        open_access_bonus=open_access_bonus,
        total_score=total,
        reasons=reasons,
    )


def rank_and_sort_papers(
    papers: list[Paper],
    query: NormalizedQuery,
    *,
    sort_by: Literal["relevance", "date", "citations"] = "relevance",
) -> list[Paper]:
    scored = [p.model_copy(update={"ranking": score_paper(p, query)}) for p in papers]

    if sort_by == "date":
        scored.sort(
            key=lambda p: (
                p.publication_year or 0,
                p.publication_date or "",
                p.ranking.total_score if p.ranking else 0.0,
            ),
            reverse=True,
        )
    elif sort_by == "citations":
        scored.sort(
            key=lambda p: (
                p.citation_count or 0,
                p.ranking.total_score if p.ranking else 0.0,
            ),
            reverse=True,
        )
    else:
        scored.sort(
            key=lambda p: p.ranking.total_score if p.ranking else 0.0,
            reverse=True,
        )

    return scored
