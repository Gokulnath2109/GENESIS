from app.core.exceptions import GenesisError


class GraphOntologyError(GenesisError):
    def __init__(self, detail: str = "Invalid graph ontology element.") -> None:
        super().__init__(422, "GRAPH_ONTOLOGY_ERROR", detail)


class GraphBackendUnavailableError(GenesisError):
    def __init__(self, detail: str = "Configured graph database backend is unavailable.") -> None:
        super().__init__(503, "GRAPH_BACKEND_UNAVAILABLE", detail)


class GraphIngestionError(GenesisError):
    def __init__(self, detail: str = "Knowledge graph ingestion failed.") -> None:
        super().__init__(422, "GRAPH_INGESTION_ERROR", detail)
