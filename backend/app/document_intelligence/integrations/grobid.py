import xml.etree.ElementTree as ET

import httpx


class GrobidAdapter:
    """Optional Apache-2.0 GROBID HTTP adapter (/api/processFulltextDocument)."""

    def __init__(self, *, base_url: str, enabled: bool = False, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.enabled = enabled
        self.timeout = timeout

    async def health_check(self) -> bool:
        if not self.enabled:
            return False
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/isalive")
                return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def process_fulltext_tei(self, pdf_bytes: bytes, filename: str) -> str | None:
        if not self.enabled:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/processFulltextDocument",
                    files={"input": (filename, pdf_bytes, "application/pdf")},
                )
                resp.raise_for_status()
                # Validate well-formed XML
                ET.fromstring(resp.text)
                return resp.text
        except (httpx.HTTPError, ET.ParseError):
            return None
