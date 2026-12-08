from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class ScientificReportingConfig:
    storage_dir: str
    max_export_bytes: int
    max_sections: int


def get_reporting_config() -> ScientificReportingConfig:
    settings = get_settings()
    return ScientificReportingConfig(
        storage_dir=settings.reporting_storage_dir,
        max_export_bytes=settings.reporting_max_export_bytes,
        max_sections=settings.reporting_max_sections,
    )
