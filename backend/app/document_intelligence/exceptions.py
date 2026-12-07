from app.core.exceptions import GenesisError


class InvalidDocumentError(GenesisError):
    def __init__(self, detail: str = "Invalid scientific document.") -> None:
        super().__init__(422, "INVALID_DOCUMENT", detail)


class EncryptedDocumentError(GenesisError):
    def __init__(self, detail: str = "Encrypted or password-protected PDFs are not supported.") -> None:
        super().__init__(422, "ENCRYPTED_DOCUMENT", detail)


class CorruptedDocumentError(GenesisError):
    def __init__(self, detail: str = "PDF document appears corrupted or unreadable.") -> None:
        super().__init__(422, "CORRUPTED_DOCUMENT", detail)


class DocumentTooLargeError(GenesisError):
    def __init__(self, detail: str = "Document exceeds maximum allowed upload size.") -> None:
        super().__init__(413, "DOCUMENT_TOO_LARGE", detail)


class PageLimitExceededError(GenesisError):
    def __init__(self, detail: str = "Document exceeds maximum allowed page count.") -> None:
        super().__init__(422, "PAGE_LIMIT_EXCEEDED", detail)


class DocumentProcessingError(GenesisError):
    def __init__(self, detail: str = "Document processing failed.") -> None:
        super().__init__(500, "DOCUMENT_PROCESSING_ERROR", detail)
