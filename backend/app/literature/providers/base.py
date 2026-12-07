import asyncio
from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.literature.schemas import NormalizedQuery, Paper, ProviderHealthInfo


class ProviderRequestError(RuntimeError):
    """Raised when an academic provider fails after retries."""

    def __init__(self, provider: str, message: str, *, rate_limited: bool = False) -> None:
        self.provider = provider
        self.rate_limited = rate_limited
        super().__init__(message)


class BaseLiteratureProvider(ABC):
    """Abstract adapter interface for external academic literature databases."""

    provider_name: str
    requires_api_key: bool = False

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        max_retries: int = 2,
        max_concurrency: int = 3,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._external_client = client

    async def _request_with_resilience(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        attempt = 0
        backoff = 0.25

        while True:
            try:
                async with self._semaphore:
                    if self._external_client is not None:
                        response = await self._external_client.request(
                            method,
                            url,
                            params=params,
                            headers=headers,
                            timeout=self.timeout,
                        )
                    else:
                        async with httpx.AsyncClient(timeout=self.timeout) as client:
                            response = await client.request(
                                method,
                                url,
                                params=params,
                                headers=headers,
                            )

                if response.status_code == 429:
                    if attempt < self.max_retries:
                        retry_after = response.headers.get("Retry-After")
                        wait_s = float(retry_after) if retry_after and retry_after.isdigit() else backoff
                        await asyncio.sleep(min(wait_s, 5.0))
                        attempt += 1
                        backoff *= 2
                        continue
                    raise ProviderRequestError(
                        self.provider_name,
                        f"{self.provider_name} rate limited (HTTP 429).",
                        rate_limited=True,
                    )

                if response.status_code >= 500:
                    if attempt < self.max_retries:
                        await asyncio.sleep(backoff)
                        attempt += 1
                        backoff *= 2
                        continue
                    raise ProviderRequestError(
                        self.provider_name,
                        f"{self.provider_name} server error (HTTP {response.status_code}).",
                    )

                response.raise_for_status()
                return response

            except ProviderRequestError:
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt < self.max_retries:
                    await asyncio.sleep(backoff)
                    attempt += 1
                    backoff *= 2
                    continue
                raise ProviderRequestError(
                    self.provider_name,
                    f"{self.provider_name} request failed: {exc}",
                ) from exc
            except httpx.HTTPStatusError as exc:
                raise ProviderRequestError(
                    self.provider_name,
                    f"{self.provider_name} HTTP error {exc.response.status_code}",
                ) from exc

    @abstractmethod
    async def search_papers(self, query: NormalizedQuery, *, limit: int = 20) -> list[Paper]:
        """Search publications and return normalized Paper records."""

    @abstractmethod
    async def get_paper(self, identifier: str) -> Paper | None:
        """Retrieve a single publication by provider ID or DOI."""

    async def get_citations(self, identifier: str, *, limit: int = 20) -> list[Paper]:
        """Retrieve citing publications when supported by the provider."""
        return []

    @abstractmethod
    async def health_check(self) -> ProviderHealthInfo:
        """Verify provider reachability and configuration status."""
