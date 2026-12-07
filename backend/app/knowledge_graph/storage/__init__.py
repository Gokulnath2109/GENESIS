from app.knowledge_graph.config import get_kg_config
from app.knowledge_graph.storage.base import GraphStore
from app.knowledge_graph.storage.memory_store import InMemoryGraphStore
from app.knowledge_graph.storage.neo4j_store import Neo4jGraphStore

_store: GraphStore | None = None


def get_graph_store() -> GraphStore:
    """
    Returns the configured GraphStore instance.
    Never silently falls back from Neo4j mode to InMemoryGraphStore.
    """
    global _store
    if _store is not None:
        return _store

    cfg = get_kg_config()
    if cfg.graph_backend == "neo4j":
        _store = Neo4jGraphStore(
            uri=cfg.neo4j_uri,
            username=cfg.neo4j_username,
            password=cfg.neo4j_password,
            database=cfg.neo4j_database,
        )
    else:
        _store = InMemoryGraphStore()
    return _store
