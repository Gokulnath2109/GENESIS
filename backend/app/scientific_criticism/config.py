from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class ScientificCriticismConfig:
    max_reviewers: int
    max_debate_rounds: int
    max_criticisms_per_reviewer: int
    max_arguments_per_round: int


def get_criticism_config() -> ScientificCriticismConfig:
    settings = get_settings()
    return ScientificCriticismConfig(
        max_reviewers=settings.criticism_max_reviewers,
        max_debate_rounds=settings.criticism_max_debate_rounds,
        max_criticisms_per_reviewer=settings.criticism_max_criticisms_per_reviewer,
        max_arguments_per_round=settings.criticism_max_arguments_per_round,
    )
