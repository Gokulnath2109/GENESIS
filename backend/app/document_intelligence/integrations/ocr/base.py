from abc import ABC, abstractmethod
from pathlib import Path


class BaseOcrAdapter(ABC):
    """Pluggable OCR interface for scanned/image-only PDF pages."""

    engine_name: str

    @abstractmethod
    def is_available(self) -> bool: ...

    @abstractmethod
    async def extract_page_text(self, pdf_path: Path, page_number: int) -> str | None: ...


class DisabledOcrAdapter(BaseOcrAdapter):
    engine_name = "disabled"

    def is_available(self) -> bool:
        return False

    async def extract_page_text(self, pdf_path: Path, page_number: int) -> str | None:
        return None
