import xml.etree.ElementTree as ET

import httpx

from app.literature.normalizer import (
    extract_year_from_date,
    normalize_arxiv_id,
    normalize_paper,
)
from app.literature.providers.base import BaseLiteratureProvider
from app.literature.schemas import (
    AuthorRecord,
    NormalizedQuery,
    Paper,
    ProviderHealthInfo,
)

_ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class ArxivProvider(BaseLiteratureProvider):
    """Adapter for arXiv Atom API (https://export.arxiv.org/api/query)."""

    provider_name = "arxiv"
    base_url = "https://export.arxiv.org/api/query"

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(timeout=timeout, client=client)

    def _parse_feed(self, xml_text: str) -> list[Paper]:
        root = ET.fromstring(xml_text)
        papers: list[Paper] = []

        for entry in root.findall("atom:entry", _ATOM_NS):
            raw_id = entry.findtext("atom:id", default="", namespaces=_ATOM_NS)
            arxiv_id = normalize_arxiv_id(raw_id)
            title = entry.findtext("atom:title", default="Untitled Preprint", namespaces=_ATOM_NS)
            summary = entry.findtext("atom:summary", default="", namespaces=_ATOM_NS)
            published = entry.findtext("atom:published", default="", namespaces=_ATOM_NS)
            pub_date = published[:10] if published else None
            year = extract_year_from_date(pub_date)

            authors: list[AuthorRecord] = []
            for author_el in entry.findall("atom:author", _ATOM_NS):
                name = author_el.findtext("atom:name", default="", namespaces=_ATOM_NS).strip()
                if name:
                    authors.append(AuthorRecord(name=name))

            pdf_url = None
            paper_url = raw_id or None
            for link_el in entry.findall("atom:link", _ATOM_NS):
                if link_el.attrib.get("title") == "pdf":
                    pdf_url = link_el.attrib.get("href")
                elif link_el.attrib.get("rel") == "alternate":
                    paper_url = link_el.attrib.get("href")

            categories = [
                cat.attrib["term"]
                for cat in entry.findall("atom:category", _ATOM_NS)
                if "term" in cat.attrib
            ][:8]

            raw_paper = Paper(
                paper_id=arxiv_id or title,
                title=title,
                abstract=summary or None,
                authors=authors,
                publication_year=year,
                publication_date=pub_date,
                arxiv_id=arxiv_id,
                venue="arXiv",
                paper_url=paper_url,
                pdf_url=pdf_url,
                is_open_access=True,
                source_providers=[self.provider_name],
                provider_record_ids={self.provider_name: arxiv_id} if arxiv_id else {},
                keywords=categories,
            )
            papers.append(normalize_paper(raw_paper))

        return papers

    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        search_query = f"all:{query.cleaned_query}"
        if query.authors:
            author_terms = " OR ".join(f'au:"{a}"' for a in query.authors)
            search_query = f"({search_query}) AND ({author_terms})"

        resp = await self._request_with_resilience(
            "GET",
            self.base_url,
            params={
                "search_query": search_query,
                "start": 0,
                "max_results": min(limit, 50),
            },
        )
        return self._parse_feed(resp.text)

    async def get_paper(self, identifier: str) -> Paper | None:
        clean_id = normalize_arxiv_id(identifier) or identifier.strip()
        resp = await self._request_with_resilience(
            "GET",
            self.base_url,
            params={"id_list": clean_id},
        )
        papers = self._parse_feed(resp.text)
        return papers[0] if papers else None

    async def health_check(self) -> ProviderHealthInfo:
        try:
            await self._request_with_resilience(
                "GET",
                self.base_url,
                params={"search_query": "all:physics", "max_results": 1},
            )
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=True,
                requires_api_key=False,
                has_api_key=False,
                message="arXiv Atom API reachable.",
            )
        except Exception as exc:
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=False,
                requires_api_key=False,
                has_api_key=False,
                message=str(exc),
            )
