from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AuthorRecord(BaseModel):
    name: str
    affiliation: str | None = None
    orcid: str | None = None


class RankingBreakdown(BaseModel):
    query_relevance: float = 0.0
    title_relevance: float = 0.0
    abstract_relevance: float = 0.0
    keyword_overlap: float = 0.0
    recency_score: float = 0.0
    citation_score: float = 0.0
    open_access_bonus: float = 0.0
    total_score: float = 0.0
    reasons: list[str] = Field(default_factory=list)


class Paper(BaseModel):
    """Normalized scientific publication record shared across all GENESIS modules."""

    paper_id: str
    title: str
    abstract: str | None = None
    authors: list[AuthorRecord] = Field(default_factory=list)
    publication_year: int | None = None
    publication_date: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    openalex_id: str | None = None
    semantic_scholar_id: str | None = None
    venue: str | None = None
    publisher: str | None = None
    paper_url: str | None = None
    pdf_url: str | None = None
    citation_count: int | None = None
    is_open_access: bool | None = None
    license: str | None = None
    source_providers: list[str] = Field(default_factory=list)
    provider_record_ids: dict[str, str] = Field(default_factory=dict)
    keywords: list[str] = Field(default_factory=list)
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ranking: RankingBreakdown | None = None


class LiteratureSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    keywords: list[str] = Field(default_factory=list)
    authors: list[str] = Field(default_factory=list)
    doi: str | None = None
    year_from: int | None = Field(default=None, ge=1800, le=2100)
    year_to: int | None = Field(default=None, ge=1800, le=2100)
    domain: str | None = None
    open_access_only: bool = False
    max_results: int = Field(default=20, ge=1, le=100)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: Literal["relevance", "date", "citations"] = "relevance"
    providers: list[str] | None = None


class NormalizedQuery(BaseModel):
    original_query: str
    cleaned_query: str
    tokens: list[str] = Field(default_factory=list)
    doi: str | None = None
    authors: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    year_from: int | None = None
    year_to: int | None = None
    open_access_only: bool = False


class ProviderStatusReport(BaseModel):
    provider: str
    success: bool
    result_count: int = 0
    duration_ms: int = 0
    error_message: str | None = None
    rate_limited: bool = False


class LiteratureSearchResponse(BaseModel):
    query: str
    normalized_query: str
    total_retrieved: int
    total_unique: int
    page: int
    page_size: int
    duration_ms: int
    successful_providers: list[str] = Field(default_factory=list)
    failed_providers: list[str] = Field(default_factory=list)
    provider_reports: list[ProviderStatusReport] = Field(default_factory=list)
    papers: list[Paper] = Field(default_factory=list)


class ProviderHealthInfo(BaseModel):
    provider: str
    healthy: bool
    requires_api_key: bool = False
    has_api_key: bool = False
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
