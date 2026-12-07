from pydantic import BaseModel

from app.core.config import get_settings


class ScientificReasoningConfig(BaseModel):
    max_expression_length: int = 500
    max_symbols: int = 20
    max_iterations: int = 200
    default_tolerance: float = 1e-8
    computation_timeout: float = 10.0
    max_dataset_size: int = 5000


def get_reasoning_config() -> ScientificReasoningConfig:
    s = get_settings()
    return ScientificReasoningConfig(
        max_expression_length=s.reasoning_max_expression_length,
        max_symbols=s.reasoning_max_symbols,
        max_iterations=s.reasoning_max_iterations,
        default_tolerance=s.reasoning_default_tolerance,
        computation_timeout=s.reasoning_computation_timeout,
        max_dataset_size=s.reasoning_max_dataset_size,
    )
