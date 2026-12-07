from pydantic import BaseModel

from app.core.config import get_settings


class ResearchGapConfig(BaseModel):
    low_confidence_max: float = 40.0
    moderate_confidence_max: float = 70.0
    max_results: int = 50
    temporal_stale_years: int = 5
    max_concurrent_analyzers: int = 4


def get_gap_config() -> ResearchGapConfig:
    s = get_settings()
    return ResearchGapConfig(
        low_confidence_max=s.gap_low_confidence_max,
        moderate_confidence_max=s.gap_moderate_confidence_max,
        max_results=s.gap_max_results,
        temporal_stale_years=s.gap_temporal_stale_years,
        max_concurrent_analyzers=s.gap_max_concurrent_analyzers,
    )
