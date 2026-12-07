import json
from pathlib import Path
from typing import Any

from app.document_intelligence.config import get_document_config


class LocalDocumentStorage:
    """Safe local filesystem storage using generated document IDs (never user paths)."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = (base_dir or get_document_config().storage_path).resolve()
        self.documents_dir = self.base_dir / "documents"
        self.extracted_dir = self.base_dir / "extracted"
        self.figures_dir = self.base_dir / "figures"
        self.cache_dir = self.base_dir / "cache"
        for folder in (self.documents_dir, self.extracted_dir, self.figures_dir, self.cache_dir):
            folder.mkdir(parents=True, exist_ok=True)

    def save_pdf(self, document_id: str, content: bytes) -> str:
        key = f"{document_id}.pdf"
        (self.documents_dir / key).write_bytes(content)
        return key

    def get_pdf_path(self, storage_key: str) -> Path:
        safe_key = Path(storage_key).name
        return self.documents_dir / safe_key

    def save_extraction_json(self, document_id: str, payload: dict[str, Any]) -> str:
        key = f"{document_id}.json"
        (self.extracted_dir / key).write_text(
            json.dumps(payload, default=str, indent=2), encoding="utf-8"
        )
        return key

    def load_extraction_json(self, extraction_key: str) -> dict[str, Any] | None:
        safe_key = Path(extraction_key).name
        path = self.extracted_dir / safe_key
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def save_figure_asset(self, document_id: str, figure_id: str, ext: str, data: bytes) -> str:
        safe_ext = ext.lstrip(".") or "bin"
        key = f"{document_id}_{figure_id}.{safe_ext}"
        (self.figures_dir / key).write_bytes(data)
        return f"figures/{key}"

    def delete_document_artifacts(self, storage_key: str, extraction_key: str | None) -> None:
        pdf_path = self.get_pdf_path(storage_key)
        if pdf_path.exists():
            pdf_path.unlink()
        if extraction_key:
            ext_path = self.extracted_dir / Path(extraction_key).name
            if ext_path.exists():
                ext_path.unlink()
