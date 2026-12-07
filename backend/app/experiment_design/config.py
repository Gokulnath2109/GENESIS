from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class ExperimentDesignConfig:
    max_factors: int
    max_combinations: int
    max_candidates: int
    max_replicates: int
    default_random_seed: int


def get_experiment_design_config() -> ExperimentDesignConfig:
    settings = get_settings()
    return ExperimentDesignConfig(
        max_factors=settings.experiment_max_factors,
        max_combinations=settings.experiment_max_combinations,
        max_candidates=settings.experiment_max_candidates,
        max_replicates=settings.experiment_max_replicates,
        default_random_seed=settings.experiment_default_random_seed,
    )
