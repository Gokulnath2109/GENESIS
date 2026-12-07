import shutil
from pathlib import Path

from app.document_intelligence.integrations.ocr.base import BaseOcrAdapter


class TesseractOcrAdapter(BaseOcrAdapter):
    """Optional local Tesseract OCR adapter (not required for core Module 04)."""

    engine_name = "tesseract"

    def is_available(self) -> bool:
        return shutil.which("tesseract") is not None

    async def extract_page_text(self, pdf_path: Path, page_number: int) -> str | None:
        if not self.is_available():
            return None
        # Integration hook reserved for explicit OCR-enabled deployments
        return None
