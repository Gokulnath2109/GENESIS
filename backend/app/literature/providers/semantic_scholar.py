from typing import Any

import httpx

from app.literature.normalizer import normalize_arxiv_id, normalize_doi, normalize_paper
from app.literature.providers.base import BaseLiteratureProvider
from app.literature.schemas import (
    AuthorRecord,
    NormalizedQuery,
    Paper,
    ProviderHealthInfo,
)

_S2_FIELDS = (
    "paperId,title,abstract,year,publicationDate,venue,citationCount,"
    "isOpenAccess,openAccessPdf,authors,externalIds,url,fieldsOfStudy"
)


class SemanticScholarProvider(BaseLiteratureProvider):
    """Adapter for Semantic Scholar Academic Graph API."""

    provider_name = "semantic_scholar"
    base_url = "https://api.semanticscholar.org/graph/v1"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        timeout: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(timeout=timeout, client=client)
        self.api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key} if self.api_key else {}

    def _parse_item(self, item: dict[str, Any]) -> Paper:
        ext_ids = item.get("externalIds") or {}
        doi = normalize_doi(ext_ids.get("DOI"))
        arxiv_id = normalize_arxiv_id(ext_ids.get("ArXiv"))
        s2_id = item.get("paperId")
        oa_pdf = item.get("openAccessPdf") or {}

        authors = [
            AuthorRecord(name=a.get("name"))
            for a in (item.get("authors") or [])
            if a.get("name")
        ]

        raw_paper = Paper(
            paper_id=s2_id or doi or item.get("title", "unknown"),
            title=item.get("title") or "Untitled Publication",
            abstract=item.get("abstract"),
            authors=authors,
            publication_year=item.get("year"),
            publication_date=item.get("publicationDate"),
            doi=doi,
            arxiv_id=arxiv_id,
            semantic_scholar_id=s2_id,
            venue=item.get("venue") or None,
            paper_url=item.get("url"),
            pdf_url=oa_pdf.get("url"),
            citation_count=item.get("citationCount"),
            is_open_access=item.get("isOpenAccess"),
            source_providers=[self.provider_name],
            provider_record_ids={self.provider_name: s2_id} if s2_id else {},
            keywords=list(item.get("fieldsOfStudy") or [])[:8],
        )
        return normalize_paper(raw_paper)

    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        if query.doi:
            paper = await self.get_paper(f"DOI:{query.doi}")
            return [paper] if paper else []

        params: dict[str, Any] = {
            "query": query.cleaned_query,
            "limit": min(limit, 50),
            "fields": _S2_FIELDS,
        }
        if query.year_from is not None or query.year_to is not None:
            start = query.year_from or ""
            end = query.year_to or ""
            params["year"] = f"{start}-{end}"

        resp = await self._request_with_resilience(
            "GET",
            f"{self.base_url}/paper/search",
            params=params,
            headers=self._headers(),
        )
        return [self._parse_item(p) for p in (resp.json().get("data") or [])]

    async def get_paper(self, identifier: str) -> Paper | None:
        resp = await self._request_with_resilience(
            "GET",
            f"{self.base_url}/paper/{identifier}",
            params={"fields": _S2_FIELDS},
            headers=self._headers(),
        )
        return self._parse_item(resp.json())

    async def get_citations(self, identifier: str, *, limit: int = 20) -> list[Paper]:
        resp = await self._request_with_resilience(
            "GET",
            f"{self.base_url}/paper/{identifier}/citations",
            params={"fields": _S2_FIELDS, "limit": min(limit, 50)},
            headers=self._headers(),
        )
        items = resp.json().get("data") or []
        return [
            self._parse_item(entry["citingPaper"])
            for entry in items
            if entry.get("citingPaper")
        ]

    async def health_check(self) -> ProviderHealthInfo:
        try:
            await self._request_with_resilience(
                "GET",
                f"{self.base_url}/paper/search",
                params={"query": "battery", "limit": 1, "fields": "paperId"},
                headers=self._headers(),
            )
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=True,
                requires_api_key=False,
                has_api_key=bool(self.api_key),
                message="Semantic Scholar API reachable.",
            )
        except Exception as exc:
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=False,
                requires_api_key=False,
                has_api_key=bool(self.api_key),
                message=str(exc),
            )
