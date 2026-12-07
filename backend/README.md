# PROJECT GENESIS — Module 02: Central Orchestration Engine

FastAPI + LangGraph + PostgreSQL backend coordinating multi-agent scientific discovery workflows for **PROJECT GENESIS**.

## Architecture Overview

- **API Gateway (`app/api/v1/`)**: Versioned REST + SSE endpoints compatible with Module 01 (`frontend/`).
- **Research Workflow Planner (`app/orchestration/planner.py`)**: Pluggable `BaseResearchPlanner` interface with `DeterministicBaselinePlanner` (explicitly non-LLM baseline).
- **Agent Infrastructure (`app/agents/`)**: Abstract `BaseAgent`, capability-based `AgentRegistry`, 12 initial scientific agent capability contracts, and development-only `DemoAgent`.
- **LangGraph Engine (`app/orchestration/graph.py`, `engine.py`)**: 10-node `StateGraph` supporting parallel root execution, dependency resolution, controlled retries with exponential backoff, LangGraph `interrupt(...)` human approval checkpoints, and durable state persistence.
- **Communication (`app/communication/`)**: Structured Pydantic `AgentMessage` and `WorkflowEvent` models with SSE streaming (`GET /api/v1/projects/{id}/agents/stream` and `GET /api/v1/workflows/{id}/events`).

## Quickstart (Local Development)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Copy `.env.example` to `.env` (or use the preconfigured SQLite local dev `.env` for quickstart without PostgreSQL):

```bash
uvicorn app.main:app --reload --port 8000
```

Open Swagger API docs at `http://localhost:8000/docs`.

## PostgreSQL & Migrations

```bash
docker compose up -d postgres redis
alembic upgrade head
```

## Verification

```bash
pytest
ruff check app tests
mypy app
```


## Module 04 — Document Intelligence Dependencies & Licenses

- `pdfplumber` (MIT License) — native PDF page/text/table/image-box extraction
- `pypdf` (BSD-3-Clause License) — PDF metadata, encryption/corruption checks, and embedded image extraction
- `reportlab` (BSD-3-Clause License, dev/test only) — synthetic scientific PDF test fixtures
- Optional integrations (disabled by default): GROBID (`Apache-2.0`), Tesseract (`Apache-2.0`), Ollama (`MIT`).


## Module 05 — Knowledge Graph Dependencies & Licenses

- `neo4j` Python Driver (Apache-2.0 License) — asynchronous Cypher integration via `AsyncGraphDatabase`.
- **Neo4j Community Edition Server** (external service, not bundled): licensed under **GPLv3**. Local development and automated tests run against the non-persistent `InMemoryGraphStore` (`GRAPH_BACKEND=memory`) without requiring a Neo4j server.
