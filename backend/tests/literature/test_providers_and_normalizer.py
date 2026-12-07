import httpx
import pytest

from app.literature.normalizer import (
    clean_html_abstract,
    normalize_doi,
    reconstruct_openalex_abstract,
)
from app.literature.providers import (
    ArxivProvider,
    CrossrefProvider,
    OpenAlexProvider,
    ProviderRequestError,
    SemanticScholarProvider,
)
from app.literature.schemas import NormalizedQuery


def test_normalizer_helpers():
    assert normalize_doi("https://doi.org/10.1038/S41586-024-0001") == "10.1038/s41586-024-0001"
    assert normalize_doi("DOI: 10.1000/XYZ") == "10.1000/xyz"
    assert (
        reconstruct_openalex_abstract({"Solid": [0], "state": [1], "battery": [2]})
        == "Solid state battery"
    )
    assert (
        clean_html_abstract("<jats:p>Ionic conductivity &amp; stability.</jats:p>")
        == "Ionic conductivity & stability."
    )


@pytest.mark.asyncio
async def test_openalex_provider_parses_and_reconstructs_abstract():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "https://openalex.org/W12345",
                        "doi": "https://doi.org/10.1016/j.jpowsour.2025.001",
                        "title": "Garnet Solid Electrolytes",
                        "publication_year": 2025,
                        "publication_date": "2025-03-10",
                        "cited_by_count": 42,
                        "abstract_inverted_index": {"Garnet": [0], "LLZO": [1], "electrolytes": [2]},
                        "authorships": [
                            {"author": {"display_name": "Elena Vance"}, "institutions": [{"display_name": "COE"}]}
                        ],
                        "open_access": {"is_oa": True, "oa_url": "https://example.org/oa.pdf"},
                        "primary_location": {
                            "landing_page_url": "https://example.org/paper",
                            "source": {"display_name": "Journal of Power Sources"},
                        },
                    }
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAlexProvider(client=client)
    papers = await provider.search_papers(NormalizedQuery(original_query="LLZO", cleaned_query="LLZO"))
    assert len(papers) == 1
    p = papers[0]
    assert p.doi == "10.1016/j.jpowsour.2025.001"
    assert p.abstract == "Garnet LLZO electrolytes"
    assert p.openalex_id == "W12345"
    assert p.source_providers == ["openalex"]
    await client.aclose()


@pytest.mark.asyncio
async def test_crossref_provider_cleans_html_and_parses_dates():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "message": {
                    "items": [
                        {
                            "DOI": "10.1021/acsnano.2024.11",
                            "title": ["Cu-N4 Single-Atom Photocatalysts"],
                            "abstract": "<jats:p>Selective CO2 photoreduction.</jats:p>",
                            "author": [{"given": "Ada", "family": "Lovelace"}],
                            "issued": {"date-parts": [[2024, 6, 15]]},
                            "container-title": ["ACS Nano"],
                            "is-referenced-by-count": 19,
                        }
                    ]
                }
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = CrossrefProvider(mailto="lab@genesis.edu", client=client)
    papers = await provider.search_papers(NormalizedQuery(original_query="Cu-N4", cleaned_query="Cu-N4"))
    assert len(papers) == 1
    assert papers[0].abstract == "Selective CO2 photoreduction."
    assert papers[0].publication_date == "2024-06-15"
    assert papers[0].venue == "ACS Nano"
    await client.aclose()


@pytest.mark.asyncio
async def test_semantic_scholar_and_arxiv_providers():
    def s2_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "paperId": "s2-abc",
                        "title": "CRISPR Off-Target Modeling",
                        "abstract": "Chromatin accessibility impacts Cas9 cleavage.",
                        "year": 2024,
                        "citationCount": 33,
                        "isOpenAccess": True,
                        "externalIds": {"DOI": "10.1038/s41587-024-01", "ArXiv": "2401.0001"},
                        "authors": [{"name": "Jennifer Doudna"}],
                    }
                ]
            },
        )

    s2_client = httpx.AsyncClient(transport=httpx.MockTransport(s2_handler))
    s2 = SemanticScholarProvider(client=s2_client)
    s2_papers = await s2.search_papers(NormalizedQuery(original_query="CRISPR", cleaned_query="CRISPR"))
    assert len(s2_papers) == 1
    assert s2_papers[0].semantic_scholar_id == "s2-abc"
    assert s2_papers[0].arxiv_id == "2401.0001"
    await s2_client.aclose()

    arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2501.12345v2</id>
        <published>2025-01-20T00:00:00Z</published>
        <title>Quantum Battery Charging Dynamics</title>
        <summary>We study collective charging speedups.</summary>
        <author><name>Max Planck</name></author>
        <link rel="alternate" href="https://arxiv.org/abs/2501.12345v2" />
        <link title="pdf" href="https://arxiv.org/pdf/2501.12345v2" />
      </entry>
    </feed>"""

    ax_client = httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=arxiv_xml)))
    ax = ArxivProvider(client=ax_client)
    ax_papers = await ax.search_papers(NormalizedQuery(original_query="quantum battery", cleaned_query="quantum battery"))
    assert len(ax_papers) == 1
    assert ax_papers[0].arxiv_id == "2501.12345"
    assert ax_papers[0].pdf_url == "https://arxiv.org/pdf/2501.12345v2"
    await ax_client.aclose()


@pytest.mark.asyncio
async def test_provider_handles_429_rate_limit_and_retries():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json={"results": []})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAlexProvider(client=client)
    res = await provider.search_papers(NormalizedQuery(original_query="test", cleaned_query="test"))
    assert res == []
    assert calls == 2
    await client.aclose()

    # Persistent 429 raises ProviderRequestError with rate_limited=True
    always_429 = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(429, headers={"Retry-After": "0"}))
    )
    failing = OpenAlexProvider(client=always_429)
    with pytest.raises(ProviderRequestError) as exc_info:
        await failing.search_papers(NormalizedQuery(original_query="test", cleaned_query="test"))
    assert exc_info.value.rate_limited is True
    await always_429.aclose()
