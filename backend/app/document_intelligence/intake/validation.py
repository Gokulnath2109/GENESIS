import hashlib
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.document_intelligence.exceptions import (
    CorruptedDocumentError,
    DocumentTooLargeError,
    EncryptedDocumentError,
    InvalidDocumentError,
    PageLimitExceededError,
)

ALLOWED_EXTENSIONS = {".pdf"}
ALLOWED_MIME_TYPES = {"application/pdf", "application/x-pdf", "application/octet-stream"}


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "document.pdf"
    base = Path(filename).name.strip()
    return base or "document.pdf"


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def validate_pdf_bytes(
    *,
    content: bytes,
    filename: str | None,
    content_type: str | None,
    max_upload_bytes: int,
    max_pages: int,
) -> tuple[str, int, str]:
    """
    Validates uploaded PDF bytes.
    Returns (sanitized_filename, page_count, sha256_hash).
    """
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidDocumentError(f"Unsupported file extension '{ext or 'none'}'. Only .pdf is supported.")

    if content_type and content_type.lower().split(";")[0].strip() not in ALLOWED_MIME_TYPES:
        raise InvalidDocumentError(f"Unsupported MIME type '{content_type}'.")

    if len(content) == 0:
        raise InvalidDocumentError("Uploaded file is empty (0 bytes).")

    if len(content) > max_upload_bytes:
        raise DocumentTooLargeError(
            f"File size ({len(content)} bytes) exceeds limit ({max_upload_bytes} bytes)."
        )

    if not content.lstrip().startswith(b"%PDF-"):
        raise InvalidDocumentError("File does not have a valid %PDF- signature.")

    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise EncryptedDocumentError()
        page_count = len(reader.pages)
    except EncryptedDocumentError:
        raise
    except (PdfReadError, Exception) as exc:
        raise CorruptedDocumentError(f"Unable to parse PDF structure: {exc}") from exc

    if page_count == 0:
        raise InvalidDocumentError("PDF contains zero pages.")

    if page_count > max_pages:
        raise PageLimitExceededError(
            f"PDF has {page_count} pages, exceeding configured limit of {max_pages}."
        )

    return safe_name, page_count, compute_sha256(content)
