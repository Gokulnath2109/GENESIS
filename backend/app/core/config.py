from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized validated configuration for GENESIS Module 02."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GENESIS"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False

    database_url: str = Field(..., min_length=10)
    langgraph_checkpoint_mode: Literal["postgres", "memory"] = "memory"
    langgraph_postgres_uri: str | None = None
    redis_url: str = "redis://localhost:6379/0"

    mock_agent_mode: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000"

    jwt_secret_key: str = Field(..., min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    default_task_timeout_seconds: float = 30.0
    default_max_retries: int = 2
    max_concurrent_tasks: int = 4
    max_request_body_bytes: int = 26_214_400

    # Module 03: Scientific Literature Retrieval Engine
    openalex_api_key: str | None = None
    semantic_scholar_api_key: str | None = None
    crossref_mailto: str | None = None
    literature_search_timeout: float = 20.0
    literature_max_results: int = 50
    literature_cache_ttl: int = 3600
    literature_mock_mode: bool = False

    # Module 04: Scientific Document Intelligence Engine
    document_storage_path: str = "./storage"
    document_max_upload_mb: int = 50
    document_max_pages: int = 500
    document_processing_timeout: float = 300.0
    document_max_concurrent_tasks: int = 2
    document_ocr_enabled: bool = False
    grobid_enabled: bool = False
    grobid_base_url: str = "http://localhost:8070"
    ollama_enabled: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    document_mock_mode: bool = False

    # Module 05: Scientific Knowledge Graph Engine
    graph_backend: Literal["memory", "neo4j"] = "memory"
    graph_mock_mode: bool = True
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"
    graph_max_hops: int = 2
    graph_max_nodes: int = 200
    graph_ingestion_batch_size: int = 500
    graph_llm_extraction_enabled: bool = False

    # Module 06: Research Gap Discovery Engine
    gap_low_confidence_max: float = 40.0
    gap_moderate_confidence_max: float = 70.0
    gap_max_results: int = 50
    gap_temporal_stale_years: int = 5
    gap_max_concurrent_analyzers: int = 4

    # Module 07: Hypothesis Generation Engine
    hypothesis_max_candidates: int = 20
    hypothesis_min_quality_score: float = 35.0
    hypothesis_max_concurrent_generators: int = 4
    hypothesis_similarity_threshold: float = 0.85

    # Module 08: Scientific Reasoning & Mathematical Analysis Engine
    reasoning_max_expression_length: int = 500
    reasoning_max_symbols: int = 20
    reasoning_max_iterations: int = 200
    reasoning_default_tolerance: float = 1e-8
    reasoning_computation_timeout: float = 10.0
    reasoning_max_dataset_size: int = 5000

    # Module 09: Experiment Design Engine
    experiment_max_factors: int = 6
    experiment_max_combinations: int = 64
    experiment_max_candidates: int = 5
    experiment_max_replicates: int = 500
    experiment_default_random_seed: int = 42

    # Module 10: Scientific Simulation Engine
    simulation_max_state_variables: int = 20
    simulation_max_equations: int = 20
    simulation_max_steps: int = 10000
    simulation_max_sweep_combinations: int = 100
    simulation_max_monte_carlo_samples: int = 2000
    simulation_max_output_points: int = 2000
    simulation_timeout_seconds: float = 15.0
    simulation_storage_dir: str = "./storage/simulations"

    # Module 11: Scientific Criticism & Agent Debate Engine
    criticism_max_reviewers: int = 9
    criticism_max_debate_rounds: int = 3
    criticism_max_criticisms_per_reviewer: int = 10
    criticism_max_arguments_per_round: int = 20

    # Module 12: Scientific Validation Engine
    validation_max_criteria: int = 50
    validation_numerical_tolerance: float = 1e-6
    validation_timeout_seconds: float = 20.0

    # Module 13: Scientific Reporting Engine
    reporting_storage_dir: str = "./storage/reports"
    reporting_max_export_bytes: int = 10485760
    reporting_max_sections: int = 40

    @field_validator("api_v1_prefix")
    @classmethod
    def normalize_prefix(cls, value: str) -> str:
        if not value.startswith("/"):
            return f"/{value}"
        return value.rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
