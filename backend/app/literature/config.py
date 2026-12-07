from pydantic import BaseModel

from app.core.config import get_settings


class LiteratureConfig(BaseModel):
    openalex_api_key: str | None = None
    semantic_scholar_api_key: str | None = None
    crossref_mailto: str | None = None
    search_timeout: float = 20.0
    max_results: int = 50
    cache_ttl_seconds: int = 3600
    mock_mode: bool = False


def get_literature_config() -> LiteratureConfig:
    s = get_settings()
    return LiteratureConfig(
        openalex_api_key=s.openalex_api_key or None,
        semantic_scholar_api_key=s.semantic_scholar_api_key or None,
        crossref_mailto=s.crossref_mailto or None,
        search_timeout=s.literature_search_timeout,
        max_results=s.literature_max_results,
        cache_ttl_seconds=s.literature_cache_ttl,
        mock_mode=s.literature_mock_mode,
    )
