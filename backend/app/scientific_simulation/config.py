from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class SimulationConfig:
    max_state_variables: int
    max_equations: int
    max_steps: int
    max_sweep_combinations: int
    max_monte_carlo_samples: int
    max_output_points: int
    timeout_seconds: float
    storage_dir: str


def get_simulation_config() -> SimulationConfig:
    settings = get_settings()
    return SimulationConfig(
        max_state_variables=settings.simulation_max_state_variables,
        max_equations=settings.simulation_max_equations,
        max_steps=settings.simulation_max_steps,
        max_sweep_combinations=settings.simulation_max_sweep_combinations,
        max_monte_carlo_samples=settings.simulation_max_monte_carlo_samples,
        max_output_points=settings.simulation_max_output_points,
        timeout_seconds=settings.simulation_timeout_seconds,
        storage_dir=settings.simulation_storage_dir,
    )
