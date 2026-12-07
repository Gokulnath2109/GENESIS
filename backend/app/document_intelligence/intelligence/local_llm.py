from typing import Any

import httpx
from pydantic import BaseModel, ValidationError


class OllamaClient:
    """Optional local LLM client via Ollama HTTP API (disabled by default)."""

    def __init__(self, *, base_url: str, model: str, enabled: bool = False, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.enabled = enabled
        self.timeout = timeout

    async def generate_structured(
        self,
        prompt: str,
        schema: type[BaseModel],
    ) -> BaseModel | None:
        if not self.enabled:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "format": "json",
                    },
                )
                resp.raise_for_status()
                raw_json: Any = resp.json().get("response", "{}")
                return schema.model_validate_json(raw_json)
        except (httpx.HTTPError, ValidationError, ValueError):
            return None
