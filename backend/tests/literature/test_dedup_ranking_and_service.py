import pytest

from app.literature.deduplicator import deduplicate_papers
from app.literature.providers.base import BaseLiteratureProvider, ProviderRequestError
from app.literature.query_processor import LiteratureQueryProcessor
from app.literature.ranking import rank_and_sort_papers
from app.literature.schemas import (
    AuthorRecord,
    LiteratureSearchRequest,
    NormalizedQuery,
    Paper,
    ProviderHealthInfo,
)
from app.literature.search_service import LiteratureSearchService


class StubProvider(BaseLiteratureProvider):
    def __init__(self, name: str, papers: list[Paper] | None = None, fail: bool = False):
        super().__init__()
        self.provider_name = name
        self._papers = papers or []
        self._fail = fail

    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        if self._fail:
            raise ProviderRequestError(self.provider_name, f"{self.provider_name} timed out")
        return self._papers[:limit]

    async def get_paper(self, identifier: str) -> Paper | None:
        return self._papers[0] if self._papers else None

    async def health_check(self) -> ProviderHealthInfo:
        return ProviderHealthInfo(
            provider=self.provider_name,
            healthy=not self._fail,
            message="ok" if not self._fail else "failed",
        )


def test_deduplication_merges_by_doi_and_avoids_false_title_merge():
    p1 = Paper(
        paper_id="doi:10.1000/a",
        title="Solid-State Electrolyte Conductivity",
        doi="10.1000/a",
        publication_year=2025,
        authors=[AuthorRecord(name="Elena Vance")],
        source_providers=["openalex"],
        provider_record_ids={"openalex": "W1"},
    )
    p2 = Paper(
        paper_id="doi:10.1000/a",
        title="Solid-State Electrolyte Conductivity",
        abstract="Detailed EIS impedance measurements.",
        doi="10.1000/a",
        publication_year=2025,
        citation_count=25,
        source_providers=["crossref"],
        provider_record_ids={"crossref": "10.1000/a"},
    )
    # Distinct paper with similar title, different year and different author
    p3 = Paper(
        paper_id="paper:distinct",
        title="Solid-State Electrolyte Conductivity II",
        publication_year=2019,
        authors=[AuthorRecord(name="John Smith")],
        source_providers=["arxiv"],
    )

    deduped = deduplicate_papers([p1, p2, p3])
    assert len(deduped) == 2
    merged = deduped[0]
    assert set(merged.source_providers) == {"openalex", "crossref"}
    assert merged.abstract == "Detailed EIS impedance measurements."
    assert merged.citation_count == 25


def test_query_processor_and_ranking_sorting():
    qp = LiteratureQueryProcessor()
    nq = qp.process(
        LiteratureSearchRequest(
            query="solar energy storage efficiency",
            keywords=["perovskite"],
            year_from=2020,
        )
    )
    assert "solar" in nq.tokens
    assert "perovskite" in nq.keywords

    p_high = Paper(
        paper_id="p1",
        title="Solar Energy Storage Efficiency in Perovskite Cells",
        abstract="We optimize solar energy storage efficiency.",
        publication_year=2025,
        citation_count=10,
        is_open_access=True,
    )
    p_low = Paper(
        paper_id="p2",
        title="Unrelated Polymer Synthesis",
        publication_year=2018,
        citation_count=500,
        is_open_access=False,
    )

    ranked_rel = rank_and_sort_papers([p_low, p_high], nq, sort_by="relevance")
    assert ranked_rel[0].paper_id == "p1"
    assert ranked_rel[0].ranking is not None
    assert ranked_rel[0].ranking.total_score > ranked_rel[1].ranking.total_score

    ranked_cit = rank_and_sort_papers([p_low, p_high], nq, sort_by="citations")
    assert ranked_cit[0].paper_id == "p2"


@pytest.mark.asyncio
async def test_search_service_partial_failure_pagination_and_cache():
    papers_oa = [
        Paper(
            paper_id="doi:10.1/1",
            title="Solar Storage Paper A",
            doi="10.1/1",
            publication_year=2025,
            source_providers=["openalex"],
        ),
        Paper(
            paper_id="doi:10.1/2",
            title="Solar Storage Paper B",
            doi="10.1/2",
            publication_year=2024,
            source_providers=["openalex"],
        ),
    ]
    service = LiteratureSearchService(
        providers=[
            StubProvider("openalex", papers=papers_oa),
            StubProvider("crossref", fail=True),
        ]
    )

    res = await service.search(
        LiteratureSearchRequest(query="solar storage", page=1, page_size=1, max_results=10)
    )
    assert res.successful_providers == ["openalex"]
    assert res.failed_providers == ["crossref"]
    assert res.total_retrieved == 2
    assert res.total_unique == 2
    assert len(res.papers) == 1

    # Second identical call hits cache
    res_cached = await service.search(
        LiteratureSearchRequest(query="solar storage", page=1, page_size=1, max_results=10)
    )
    assert res_cached.papers[0].paper_id == res.papers[0].paper_id
