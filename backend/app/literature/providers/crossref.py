from typing import Any

import httpx

from app.literature.normalizer import clean_html_abstract, normalize_doi, normalize_paper
from app.literature.providers.base import BaseLiteratureProvider
from app.literature.schemas import (
    AuthorRecord,
    NormalizedQuery,
    Paper,
    ProviderHealthInfo,
)


class CrossrefProvider(BaseLiteratureProvider):
    """Adapter for Crossref REST API (https://api.crossref.org)."""

    provider_name = "crossref"
    base_url = "https://api.crossref.org"

    def __init__(
        self,
        *,
        mailto: str | None = None,
        timeout: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(timeout=timeout, client=client)
        self.mailto = mailto

    def _headers(self) -> dict[str, str]:
        ua = "PROJECT-GENESIS/0.3"
        if self.mailto:
            ua += f" (mailto:{self.mailto})"
        return {"User-Agent": ua}

    def _parse_item(self, item: dict[str, Any]) -> Paper:
        doi = normalize_doi(item.get("DOI"))
        titles = item.get("title") or []
        title = titles[0] if titles else "Untitled Publication"

        authors: list[AuthorRecord] = []
        for auth in item.get("author") or []:
            given = auth.get("given") or ""
            family = auth.get("family") or ""
            name = f"{given} {family}".strip() or auth.get("name") or ""
            if not name:
                continue
            affs = auth.get("affiliation") or []
            affiliation = affs[0].get("name") if affs else None
            authors.append(
                AuthorRecord(
                    name=name,
                    affiliation=affiliation,
                    orcid=auth.get("ORCID"),
                )
            )

        issued = (item.get("issued") or {}).get("date-parts") or []
        year: int | None = None
        pub_date: str | None = None
        if issued and issued[0]:
            parts = issued[0]
            year = int(parts[0])
            pub_date = "-".join(f"{int(p):02d}" if idx > 0 else str(p) for idx, p in enumerate(parts))

        containers = item.get("container-title") or []
        venue = containers[0] if containers else None
        licenses = item.get("license") or []
        license_url = licenses[0].get("URL") if licenses else None

        raw_paper = Paper(
            paper_id=doi or title,
            title=title,
            abstract=clean_html_abstract(item.get("abstract")),
            authors=authors,
            publication_year=year,
            publication_date=pub_date,
            doi=doi,
            venue=venue,
            publisher=item.get("publisher"),
            paper_url=item.get("URL") or (f"https://doi.org/{doi}" if doi else None),
            citation_count=item.get("is-referenced-by-count"),
            license=license_url,
            source_providers=[self.provider_name],
            provider_record_ids={self.provider_name: doi} if doi else {},
            keywords=list(item.get("subject") or [])[:8],
        )
        return normalize_paper(raw_paper)

    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        if query.doi:
            paper = await self.get_paper(query.doi)
            return [paper] if paper else []

        params: dict[str, Any] = {
            "query": query.cleaned_query,
            "rows": min(limit, 50),
        }
        if self.mailto:
            params["mailto"] = self.mailto

        filters: list[str] = []
        if query.year_from is not None:
            filters.append(f"from-pub-date:{query.year_from}-01-01")
        if query.year_to is not None:
            filters.append(f"until-pub-date:{query.year_to}-12-31")
        if filters:
            params["filter"] = ",".join(filters)

        resp = await self._request_with_resilience(
            "GET", f"{self.base_url}/works", params=params, headers=self._headers()
        )
        items = (resp.json().get("message") or {}).get("items") or []
        return [self._parse_item(item) for item in items]

    async def get_paper(self, identifier: str) -> Paper | None:
        doi = normalize_doi(identifier) or identifier.strip()
        params = {"mailto": self.mailto} if self.mailto else None
        resp = await self._request_with_resilience(
            "GET", f"{self.base_url}/works/{doi}", params=params, headers=self._headers()
        )
        msg = resp.json().get("message")
        return self._parse_item(msg) if msg else None

    async def health_check(self) -> ProviderHealthInfo:
        try:
            params: dict[str, Any] = {"rows": 1}
            if self.mailto:
                params["mailto"] = self.mailto
            await self._request_with_resilience(
                "GET", f"{self.base_url}/works", params=params, headers=self._headers()
            )
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=True,
                requires_api_key=False,
                has_api_key=bool(self.mailto),
                message="Crossref API reachable.",
            )
        except Exception as exc:
            return ProviderHealthInfo(
                provider=self.provider_name,
                healthy=False,
                requires_api_key=False,
                has_api_key=bool(self.mailto),
                message=str(exc),
            )
