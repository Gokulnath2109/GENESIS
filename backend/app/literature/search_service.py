import asyncio
import hashlib
import json
import time

from app.literature.cache import BaseLiteratureCache, InMemoryLiteratureCache
from app.literature.config import get_literature_config
from app.literature.deduplicator import deduplicate_papers
from app.literature.providers import (
    ArxivProvider,
    BaseLiteratureProvider,
    CrossrefProvider,
    OpenAlexProvider,
    ProviderRequestError,
    SemanticScholarProvider,
)
from app.literature.query_processor import LiteratureQueryProcessor
from app.literature.ranking import rank_and_sort_papers
from app.literature.schemas import (
    LiteratureSearchRequest,
    LiteratureSearchResponse,
    Paper,
    ProviderHealthInfo,
    ProviderStatusReport,
)


class LiteratureSearchService:
    """Orchestrates concurrent multi-provider search, normalization, deduplication, and ranking."""

    def __init__(
        self,
        *,
        providers: list[BaseLiteratureProvider] | None = None,
        cache: BaseLiteratureCache | None = None,
        query_processor: LiteratureQueryProcessor | None = None,
    ) -> None:
        cfg = get_literature_config()
        self.cfg = cfg
        if providers is not None:
            self.providers = {p.provider_name: p for p in providers}
        else:
            default_providers: list[BaseLiteratureProvider] = [
                OpenAlexProvider(api_key=cfg.openalex_api_key, timeout=cfg.search_timeout),
                SemanticScholarProvider(
                    api_key=cfg.semantic_scholar_api_key, timeout=cfg.search_timeout
                ),
                CrossrefProvider(mailto=cfg.crossref_mailto, timeout=cfg.search_timeout),
                ArxivProvider(timeout=cfg.search_timeout),
            ]
            self.providers = {p.provider_name: p for p in default_providers}
        self.cache = cache or InMemoryLiteratureCache()
        self.query_processor = query_processor or LiteratureQueryProcessor()

    def list_provider_names(self) -> list[str]:
        return list(self.providers.keys())

    async def check_providers_health(self) -> list[ProviderHealthInfo]:
        results = await asyncio.gather(*(p.health_check() for p in self.providers.values()))
        return list(results)

    def _cache_key(self, req: LiteratureSearchRequest) -> str:
        payload = req.model_dump(mode="json")
        raw = json.dumps(payload, sort_keys=True)
        return "search:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()

    async def search(self, req: LiteratureSearchRequest) -> LiteratureSearchResponse:
        cache_key = self._cache_key(req)
        cached = self.cache.get(cache_key)
        if isinstance(cached, LiteratureSearchResponse):
            return cached

        started = time.perf_counter()
        normalized_query = self.query_processor.process(req)

        selected_names = (
            [name for name in req.providers if name in self.providers]
            if req.providers
            else list(self.providers.keys())
        )
        selected = [self.providers[name] for name in selected_names]

        async def _query_one(
            provider: BaseLiteratureProvider,
        ) -> tuple[str, list[Paper], ProviderStatusReport]:
            t0 = time.perf_counter()
            try:
                papers = await provider.search_papers(
                    normalized_query, limit=min(req.max_results, self.cfg.max_results)
                )
                return (
                    provider.provider_name,
                    papers,
                    ProviderStatusReport(
                        provider=provider.provider_name,
                        success=True,
                        result_count=len(papers),
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                    ),
                )
            except ProviderRequestError as exc:
                return (
                    provider.provider_name,
                    [],
                    ProviderStatusReport(
                        provider=provider.provider_name,
                        success=False,
                        result_count=0,
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                        error_message=str(exc),
                        rate_limited=exc.rate_limited,
                    ),
                )
            except Exception as exc:
                return (
                    provider.provider_name,
                    [],
                    ProviderStatusReport(
                        provider=provider.provider_name,
                        success=False,
                        result_count=0,
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                        error_message=str(exc),
                    ),
                )

        provider_outcomes = await asyncio.gather(*(_query_one(p) for p in selected))

        raw_papers: list[Paper] = []
        reports: list[ProviderStatusReport] = []
        successful: list[str] = []
        failed: list[str] = []

        for name, papers, report in provider_outcomes:
            reports.append(report)
            if report.success:
                successful.append(name)
                raw_papers.extend(papers)
            else:
                failed.append(name)

        # Apply post-retrieval filters consistently across all providers
        filtered: list[Paper] = []
        for p in raw_papers:
            if req.year_from is not None and p.publication_year and p.publication_year < req.year_from:
                continue
            if req.year_to is not None and p.publication_year and p.publication_year > req.year_to:
                continue
            if req.open_access_only and p.is_open_access is False:
                continue
            if req.authors:
                author_blob = " ".join(a.name.lower() for a in p.authors)
                if not any(a.lower() in author_blob for a in req.authors):
                    continue
            filtered.append(p)

        unique_papers = deduplicate_papers(filtered)
        ranked_papers = rank_and_sort_papers(
            unique_papers, normalized_query, sort_by=req.sort_by
        )

        # Pagination
        start = (req.page - 1) * req.page_size
        end = start + req.page_size
        paged_papers = ranked_papers[: req.max_results][start:end]

        response = LiteratureSearchResponse(
            query=req.query,
            normalized_query=normalized_query.cleaned_query,
            total_retrieved=len(raw_papers),
            total_unique=len(unique_papers),
            page=req.page,
            page_size=req.page_size,
            duration_ms=int((time.perf_counter() - started) * 1000),
            successful_providers=successful,
            failed_providers=failed,
            provider_reports=reports,
            papers=paged_papers,
        )
        self.cache.set(cache_key, response, ttl_seconds=self.cfg.cache_ttl_seconds)
        return response

    async def get_paper(self, paper_id: str) -> Paper | None:
        cache_key = f"paper:{paper_id}"
        cached = self.cache.get(cache_key)
        if isinstance(cached, Paper):
            return cached

        # Route directly by prefix when possible
        clean = paper_id.strip()
        ordered_providers: list[BaseLiteratureProvider] = []
        if clean.startswith("arxiv:") and "arxiv" in self.providers:
            ordered_providers = [self.providers["arxiv"]]
            clean = clean.removeprefix("arxiv:")
        elif clean.startswith("doi:") and "openalex" in self.providers:
            ordered_providers = [
                p
                for name in ("openalex", "crossref", "semantic_scholar")
                if (p := self.providers.get(name)) is not None
            ]
            clean = clean.removeprefix("doi:")
        else:
            ordered_providers = list(self.providers.values())

        for provider in ordered_providers:
            try:
                paper = await provider.get_paper(clean)
                if paper:
                    self.cache.set(cache_key, paper, ttl_seconds=self.cfg.cache_ttl_seconds)
                    return paper
            except Exception:
                continue
        return None


_search_service: LiteratureSearchService | None = None


def get_literature_search_service() -> LiteratureSearchService:
    global _search_service
    if _search_service is None:
        _search_service = LiteratureSearchService()
    return _search_service
