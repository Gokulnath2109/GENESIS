from app.core.exceptions import GenesisError


class ScientificReportingError(GenesisError):
    def __init__(
        self,
        detail: str = "Scientific reporting error.",
        status_code: int = 422,
        code: str = "SCIENTIFIC_REPORTING_ERROR",
    ) -> None:
        super().__init__(status_code, code, detail)


class InvalidReportRequestError(ScientificReportingError):
    def __init__(self, detail: str = "Invalid scientific report request.") -> None:
        super().__init__(detail, 422, "INVALID_REPORT_REQUEST")


class ReportNotFoundError(ScientificReportingError):
    def __init__(self, detail: str = "Scientific report was not found.") -> None:
        super().__init__(detail, 404, "REPORT_NOT_FOUND")


class ReportSectionNotFoundError(ScientificReportingError):
    def __init__(self, detail: str = "Report section was not found.") -> None:
        super().__init__(detail, 404, "REPORT_SECTION_NOT_FOUND")


class ExportNotFoundError(ScientificReportingError):
    def __init__(self, detail: str = "Report export file was not found.") -> None:
        super().__init__(detail, 404, "EXPORT_NOT_FOUND")


class UnsupportedExportFormatError(ScientificReportingError):
    def __init__(self, detail: str = "Unsupported export format.") -> None:
        super().__init__(detail, 422, "UNSUPPORTED_EXPORT_FORMAT")


class ReportRenderingError(ScientificReportingError):
    def __init__(self, detail: str = "Failed to render scientific report.") -> None:
        super().__init__(detail, 500, "REPORT_RENDERING_ERROR")


class ExportSizeLimitExceededError(ScientificReportingError):
    def __init__(self, detail: str = "Exported report exceeds maximum file size limit.") -> None:
        super().__init__(detail, 413, "EXPORT_SIZE_LIMIT_EXCEEDED")


class InvalidReportStateTransitionError(ScientificReportingError):
    def __init__(self, detail: str = "Invalid report review state transition.") -> None:
        super().__init__(detail, 422, "INVALID_REPORT_STATE_TRANSITION")
