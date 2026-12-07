from typing import Any

import httpx

from app.literature.normalizer import (
    normalize_doi,
    normalize_paper,
    reconstruct_openalex_abstract,
)
from app.literature.providers.base import BaseLiteratureProvider
from app.literature.schemas import (
    AuthorRecord,
    NormalizedQuery,
    Paper,
    ProviderHealthInfo,
)


class OpenAlexProvider(BaseLiteratureProvider):
    """Adapter for OpenAlex REST API (https://api.openalex.org)."""

    provider_name = "openalex"
    base_url = "https://api.openalex.org"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        timeout: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(timeout=timeout, client=client)
        self.api_key = api_key

    def _parse_work(self, work: dict[str, Any]) -> Paper:
        oa_id = (work.get("id") or "").replace("https://openalex.org/", "") or None
        doi = normalize_doi(work.get("doi"))
        authors: list[AuthorRecord] = []
        for auth in work.get("authorships") or []:
            author_obj = auth.get("author") or {}
            name = author_obj.get("display_name")
            if not name:
                continue
            insts = auth.get("institutions") or []
            affiliation = insts[0].get("display_name") if insts else None
            authors.append(
                AuthorRecord(
                    name=name,
                    affiliation=affiliation,
                    orcid=author_obj.get("orcid"),
                )
            )

        primary_loc = work.get("primary_location") or {}
        source_obj = primary_loc.get("source") or {}
        oa_info = work.get("open_access") or {}
        concepts = [
            c.get("display_name")
            for c in (work.get("concepts") or [])
            if c.get("display_name")
        ][:8]

        raw_paper = Paper(
            paper_id=oa_id or doi or work.get("title", "unknown"),
            title=work.get("title") or work.get("display_name") or "Untitled Publication",
            abstract=reconstruct_openalex_abstract(work.get("abstract_inverted_index")),
            authors=authors,
            publication_year=work.get("publication_year"),
            publication_date=work.get("publication_date"),
            doi=doi,
            openalex_id=oa_id,
            venue=source_obj.get("display_name"),
            publisher=source_obj.get("host_organization_name"),
            paper_url=primary_loc.get("landing_page_url") or work.get("id"),
            pdf_url=primary_loc.get("pdf_url") or oa_info.get("oa_url"),
            citation_count=work.get("cited_by_count"),
            is_open_access=oa_info.get("is_oa"),
            license=primary_loc.get("license"),
            source_providers=[self.provider_name],
            provider_record_ids={self.provider_name: oa_id} if oa_id else {},
            keywords=concepts,
        )
        return normalize_paper(raw_paper)

    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        params: dict[str, Any] = {
            "per-page": min(limit, 50),
        }
        if query.doi:
            params["filter"] = f"doi:{query.doi}"
        else:
            params["search"] = query.cleaned_query
            filters: list[str] = []
            if query.year_from is not None:
                filters.append(f"publication_year:>={query.year_from}")
            if query.year_to is not None:
                filters.append(f"publication_year:<={query.year_to}")
            if query.open_access_only:
                filters.append("is_oa:true")
            if filters:
                params["filter"] = ",".join(filters)

        if self.api_key:
            params["api_key"] = self.api_key

        resp = await self._request_with_resilience(
            "GET", f"{self.base_url}/works", params=params
        )
        data = resp.json()
        return [self._parse_work(w) for w in (data.get("results") or [])]

    async def get_paper(self, identifier: str) -> Paper | None:
        clean_id = identifier.strip()
        if clean_id.startswith("10."):
            clean_id = f"https://doi.org/{clean_id}"
        params = {"api_key": self.api_key} if self.api_key else None
        resp = await self._request_with_resilience(
            "GET", f"{self.base_url}/works/{clean_id}", params=params
        )
        return self._parse_work(resp.json())

    async def get_citations(self, identifier: str, *, limit: int = 20) -> list[Paper]:
        params: dict[str, Any] = {"filter": f"cites:{identifier}", "per-page": min(limit, 50)}
        if self.api_key:
            params["api_key"] = self.api_key
        resp = await self._request_with_resilience(
            "GET", f"{self.base_url}/works", params=params
        )
        return [self._parse_work(w) for w in (resp.json().get("results") or [])]

    async def health_check(self) -> ProviderHealthInfo:
        try:
            params: dict[str, Any] = {"per-page": 1}
            if self.api_key:
                params["api_key"] = self.api_key
            await self._request_with_resilience("GET", f"{self.base_url}/works", params=params)
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=True,
                requires_api_key=False,
                has_api_key=bool(self.api_key),
                message="OpenAlex API reachable.",
            )
        except Exception as exc:
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=False,
                requires_api_key=False,
                has_api_key=bool(self.api_key),
                message=str(exc),
            )
