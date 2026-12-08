from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class ScientificValidationConfig:
    max_criteria: int
    numerical_tolerance: float
    timeout_seconds: float


def get_validation_config() -> ScientificValidationConfig:
    settings = get_settings()
    return ScientificValidationConfig(
        max_criteria=settings.validation_max_criteria,
        numerical_tolerance=settings.validation_numerical_tolerance,
        timeout_seconds=settings.validation_timeout_seconds,
    )
