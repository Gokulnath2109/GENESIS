from pydantic import BaseModel

from app.core.config import get_settings


class HypothesisConfig(BaseModel):
    max_candidates: int = 20
    min_quality_score: float = 35.0
    max_concurrent_generators: int = 4
    similarity_threshold: float = 0.85


def get_hypothesis_config() -> HypothesisConfig:
    s = get_settings()
    return HypothesisConfig(
        max_candidates=s.hypothesis_max_candidates,
        min_quality_score=s.hypothesis_min_quality_score,
        max_concurrent_generators=s.hypothesis_max_concurrent_generators,
        similarity_threshold=s.hypothesis_similarity_threshold,
    )
