from typing import Literal

from pydantic import BaseModel

from app.core.config import get_settings


class KnowledgeGraphConfig(BaseModel):
    graph_backend: Literal["memory", "neo4j"] = "memory"
    graph_mock_mode: bool = True
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"
    max_hops: int = 2
    max_nodes: int = 200
    ingestion_batch_size: int = 500
    llm_extraction_enabled: bool = False
    ollama_enabled: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"


def get_kg_config() -> KnowledgeGraphConfig:
    s = get_settings()
    return KnowledgeGraphConfig(
        graph_backend=s.graph_backend,
        graph_mock_mode=s.graph_mock_mode,
        neo4j_uri=s.neo4j_uri,
        neo4j_username=s.neo4j_username,
        neo4j_password=s.neo4j_password,
        neo4j_database=s.neo4j_database,
        max_hops=s.graph_max_hops,
        max_nodes=s.graph_max_nodes,
        ingestion_batch_size=s.graph_ingestion_batch_size,
        llm_extraction_enabled=s.graph_llm_extraction_enabled,
        ollama_enabled=s.ollama_enabled,
        ollama_base_url=s.ollama_base_url,
        ollama_model=s.ollama_model,
    )
