from pathlib import Path

from pydantic import BaseModel

from app.core.config import get_settings


class DocumentIntelligenceConfig(BaseModel):
    storage_path: Path
    max_upload_mb: int = 50
    max_pages: int = 500
    processing_timeout: float = 300.0
    max_concurrent_tasks: int = 2
    ocr_enabled: bool = False
    grobid_enabled: bool = False
    grobid_base_url: str = "http://localhost:8070"
    ollama_enabled: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    mock_mode: bool = False

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


def get_document_config() -> DocumentIntelligenceConfig:
    s = get_settings()
    return DocumentIntelligenceConfig(
        storage_path=Path(s.document_storage_path),
        max_upload_mb=s.document_max_upload_mb,
        max_pages=s.document_max_pages,
        processing_timeout=s.document_processing_timeout,
        max_concurrent_tasks=s.document_max_concurrent_tasks,
        ocr_enabled=s.document_ocr_enabled,
        grobid_enabled=s.grobid_enabled,
        grobid_base_url=s.grobid_base_url,
        ollama_enabled=s.ollama_enabled,
        ollama_base_url=s.ollama_base_url,
        ollama_model=s.ollama_model,
        mock_mode=s.document_mock_mode,
    )
