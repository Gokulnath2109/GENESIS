# PROJECT GENESIS — Module 01 Backend API Integration Contract

> [!IMPORTANT]
> This document defines the **proposed REST and Server-Sent Events (SSE) API contract** expected by Module 01 (`frontend/`). No backend endpoints are assumed to exist until the FastAPI backend is implemented. In development, `NEXT_PUBLIC_ENABLE_MOCK_MODE=true` routes all service calls through `src/services/mock/mock-adapter.ts`.

Base URL: `${NEXT_PUBLIC_API_BASE_URL}` (default: `http://localhost:8000/api/v1`)

---

## 1. Authentication & Error Envelope

- **Authentication**: Bearer JWT in `Authorization: Bearer <accessToken>` header (or HttpOnly session cookie when configured with `withCredentials`).
- **Standard Error Response** (`4xx` / `5xx`):
```json
{
  "code": "VALIDATION_ERROR",
  "detail": "Human-readable error description"
}
```

---

## 2. Endpoints

### 2.1 Authentication (`/auth`)

| Endpoint | Method | Auth | Request Schema | Response Schema (`200`/`201`) |
|---|---|---|---|---|
| `/auth/login` | `POST` | Public | `{ "email": "string", "password": "string" }` | `AuthSession` (`{ accessToken, refreshToken?, expiresAt, user }`) |
| `/auth/register` | `POST` | Public | `{ "fullName": "string", "email": "string", "institution"?: "string", "password": "string" }` | `AuthSession` |
| `/auth/forgot-password` | `POST` | Public | `{ "email": "string" }` | `{ "message": "string" }` |
| `/auth/reset-password` | `POST` | Public | `{ "token": "string", "newPassword": "string" }` | `{ "message": "string" }` |
| `/auth/logout` | `POST` | Bearer | — | `204 No Content` |

Error responses: `400 Bad Request`, `401 Unauthorized`, `409 Conflict` (duplicate email), `422 Unprocessable Entity`.

---

### 2.2 User Profile & Health (`/users`, `/health`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/users/me` | `GET` | Bearer | — | `User` |
| `/users/me` | `PATCH` | Bearer | `{ "fullName"?: "string", "institution"?: "string" }` | `User` |
| `/health` | `GET` | Public | — | `{ "status": "ok" }` |

---

### 2.3 Dashboard & Research Projects (`/dashboard`, `/projects`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/dashboard/overview` | `GET` | Bearer | — | `DashboardOverviewResponse` |
| `/projects` | `GET` | Bearer | — | `ResearchProject[]` |
| `/projects` | `POST` | Bearer | `CreateResearchProjectRequest` | `ResearchProject` (`201 Created`) |
| `/projects/{id}` | `GET` | Bearer | — | `ResearchProject` |
| `/projects/{id}` | `PATCH` | Bearer | `UpdateResearchProjectRequest` | `ResearchProject` |
| `/projects/{id}` | `DELETE` | Bearer | — | `204 No Content` |
| `/projects/{id}/workflow/start` | `POST` | Bearer | — | `ResearchProject` |

Error responses: `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

---

### 2.4 Multi-Agent Monitoring (`/projects/{id}/agents`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/projects/{id}/agents/workflow` | `GET` | Bearer | — | `AgentWorkflowResponse` (`{ projectId, projectTitle, workflowStatus, nodes, edges, lastUpdatedAt }`) |
| `/projects/{id}/agents/{agentId}/review` | `POST` | Bearer | `{ "decision": "approve" \| "reject" }` | `200 OK` |
| `/projects/{id}/agents/stream` | `GET` (SSE) | Bearer / Cookie | — | `text/event-stream` emitting `data: <AgentWorkflowResponse JSON>\n\n` |

---

### 2.5 Research Documents (`/documents`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/documents` | `GET` | Bearer | Query: `project_id?` | `ResearchDocument[]` |
| `/documents/upload` | `POST` | Bearer | `multipart/form-data` (`file`, `project_id?`) | `ResearchDocument` (`status: "uploaded"`) |
| `/documents/{id}` | `DELETE` | Bearer | — | `204 No Content` |

Note: `status` transitions asynchronously on the backend: `uploaded` -> `processing` -> `processed` | `failed`.

---

### 2.6 Future Module Endpoints (Integration-Ready)

| Module | Endpoint | Method | Auth | Response Schema |
|---|---|---|---|---|
| Module 02 (Knowledge) | `/knowledge/graph` | `GET` | Bearer | `KnowledgeGraphResponse` |
| Module 03 (Hypotheses) | `/hypotheses` | `GET` | Bearer | `HypothesisRecord[]` |
| Module 04 (Experiments) | `/experiments` | `GET` | Bearer | `ExperimentRecord[]` |
| Reports | `/reports` | `GET` | Bearer | `ResearchReport[]` |
| Reports Export | `/reports/{id}/export` | `GET` | Bearer | Binary stream (`application/pdf` or `.docx`) for `format=pdf\|docx` |

---

### 2.7 Notifications (`/notifications`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/notifications` | `GET` | Bearer | — | `NotificationItem[]` |
| `/notifications/{id}/read` | `POST` | Bearer | — | `200 OK` |
| `/notifications/preferences` | `GET` | Bearer | — | `NotificationPreferences` |
| `/notifications/preferences` | `PUT` | Bearer | `NotificationPreferences` | `NotificationPreferences` |


---

## 3. Module 02 Orchestration Engine Extensions (`/api/v1`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/projects/{id}/workflow/start` | `POST` | Bearer | `{ "idempotencyKey"?: "string", "parameters"?: object }` | `202 Accepted` (`WorkflowStartResponse`) |
| `/workflows/{workflowId}` | `GET` | Bearer | — | `WorkflowDetailResponse` |
| `/workflows/{workflowId}/tasks` | `GET` | Bearer | — | `WorkflowTaskResponse[]` |
| `/workflows/{workflowId}/cancel` | `POST` | Bearer | — | `WorkflowDetailResponse` |
| `/workflows/{workflowId}/resume` | `POST` | Bearer | `{ "decision": "approve" \| "reject", "notes"?: "string" }` | `WorkflowDetailResponse` |
| `/workflows/{workflowId}/events` | `GET` (SSE) | Bearer / Optional | — | `text/event-stream` (`WorkflowEvent` JSON frames) |
| `/agents` | `GET` | Bearer | — | `AgentMetadata[]` |
| `/agents/{agentId}` | `GET` | Bearer | — | `AgentMetadata` |
| `/approvals/pending` | `GET` | Bearer | — | `PendingApproval[]` |
| `/approvals/{workflowId}/decision` | `POST` | Bearer | `{ "decision": "approve" \| "reject", "notes"?: "string" }` | `{ "workflowId", "status" }` |


---

## 4. Module 03 Scientific Literature Retrieval Endpoints (`/api/v1`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/literature/search` | `POST` | Bearer | `LiteratureSearchRequest` | `LiteratureSearchResponse` |
| `/literature/papers/{paper_id}` | `GET` | Bearer | — | `Paper` |
| `/literature/providers` | `GET` | Bearer | — | `{ "provider": "string", "status": "string" }[]` |
| `/literature/providers/health` | `GET` | Bearer | — | `ProviderHealthInfo[]` |
| `/research/{research_id}/literature` | `GET` | Bearer | — | `Paper[]` |
| `/research/{research_id}/literature/search` | `POST` | Bearer | `LiteratureSearchRequest` (optional) | `LiteratureSearchResponse` |


---

## 5. Module 04 Scientific Document Intelligence Endpoints (`/api/v1`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/documents` | `GET` | Bearer | Query: `project_id?` | `ResearchDocumentResponse[]` |
| `/documents/upload` | `POST` | Bearer | `multipart/form-data` (`file`, `project_id?`, `source_paper_id?`) | `201 Created` (`ResearchDocumentResponse`) |
| `/documents/{document_id}` | `GET` | Bearer | — | `ResearchDocumentResponse` |
| `/documents/{document_id}` | `DELETE` | Bearer | — | `204 No Content` |
| `/documents/{document_id}/process` | `POST` | Bearer | — | `202 Accepted` (`ProcessDocumentResponse`) |
| `/documents/{document_id}/status` | `GET` | Bearer | — | `ProcessDocumentResponse` |
| `/documents/{document_id}/extraction` | `GET` | Bearer | — | `DocumentExtractionResult` (Module 05 input contract) |
| `/documents/{document_id}/pages` | `GET` | Bearer | — | `DocumentPage[]` |
| `/documents/{document_id}/sections` | `GET` | Bearer | — | `DocumentSection[]` |
| `/documents/{document_id}/tables` | `GET` | Bearer | — | `ExtractedTable[]` |
| `/documents/{document_id}/figures` | `GET` | Bearer | — | `ExtractedFigure[]` |
| `/documents/{document_id}/equations` | `GET` | Bearer | — | `ExtractedEquation[]` |
| `/documents/{document_id}/references` | `GET` | Bearer | — | `ExtractedReference[]` |
| `/documents/{document_id}/entities` | `GET` | Bearer | — | `ScientificEntity[]` |
| `/documents/{document_id}/claims` | `GET` | Bearer | — | `ScientificClaim[]` |


---

## 6. Module 05 Scientific Knowledge Graph Endpoints (`/api/v1`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/knowledge/ingest/documents/{document_id}` | `POST` | Bearer | — | `202 Accepted` (`GraphIngestionResult`) |
| `/research/{research_id}/knowledge/ingest` | `POST` | Bearer | — | `202 Accepted` (`GraphIngestionResult[]`) |
| `/knowledge/ingestion/{ingestion_id}` | `GET` | Bearer | — | `GraphIngestionResult` |
| `/knowledge/entities` | `GET` | Bearer | Query: `q`, `entity_type?`, `research_id?`, `limit` | `GraphEntityNode[]` |
| `/knowledge/entities/{entity_id}` | `GET` | Bearer | — | `{ entity, relationships, evidence }` |
| `/knowledge/entities/{entity_id}/relationships` | `GET` | Bearer | Query: `max_hops` | `RelationshipAssertion[]` |
| `/knowledge/entities/{entity_id}/evidence` | `GET` | Bearer | — | `EvidencePassageNode[]` |
| `/knowledge/graph` | `GET` | Bearer | Query: `project_id?`, `max_hops`, `max_nodes` | `ReactFlowKnowledgeGraphResponse` |
| `/research/{research_id}/knowledge/graph` | `GET` | Bearer | Query: `max_hops`, `max_nodes` | `ReactFlowKnowledgeGraphResponse` |
| `/knowledge/graph/statistics` | `GET` | Bearer | Query: `research_id?` | `GraphStatistics` |
| `/knowledge/graph/related` | `GET` | Bearer | Query: `entity_id`, `max_hops` | `RelationshipAssertion[]` |
| `/knowledge/search` | `POST` | Bearer | `KnowledgeSearchRequest` | `GraphEntityNode[]` |
| `/knowledge/relationships/review` | `GET` | Bearer | — | `RelationshipAssertion[]` |
| `/knowledge/relationships/{assertion_id}/verify` | `POST` | Bearer | Query: `notes?` | `RelationshipAssertion` |
| `/knowledge/relationships/{assertion_id}/reject` | `POST` | Bearer | Query: `notes?` | `RelationshipAssertion` |
| `/knowledge/entities/merge` | `POST` | Bearer | `EntityMergeRequest` | `EntityMergeRecord` |
| `/knowledge/contradictions` | `GET` | Bearer | Query: `research_id?` | `ContradictionCandidate[]` |


---

## 7. Module 06 Research Gap Discovery Endpoints (`/api/v1`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/research-gaps/discover` | `POST` | Bearer | `DiscoverGapsRequest` | `DiscoverGapsResponse` |
| `/research-gaps` | `GET` | Bearer | Query: `research_id?`, `category?`, `domain?`, `min_confidence?`, `min_importance?`, `validation_status?`, `page`, `page_size` | `GapListResponse` |
| `/research-gaps/{gap_id}` | `GET` | Bearer | — | `ResearchGapCandidate` |
| `/research-gaps/{gap_id}/validation` | `PATCH` | Bearer | `UpdateGapValidationRequest` | `ResearchGapCandidate` |
| `/research-gaps/{gap_id}/opportunities` | `GET` | Bearer | — | `ResearchOpportunity[]` |

Error responses: `401 Unauthorized`, `404 Not Found` (`GAP_NOT_FOUND`), `409 Conflict` (`INVALID_VALIDATION_TRANSITION`), `422 Unprocessable Entity`.


---

## 8. Module 07 Hypothesis Generation Endpoints (`/api/v1`)

| Endpoint | Method | Auth | Request Schema | Response Schema |
|---|---|---|---|---|
| `/hypotheses/generate` | `POST` | Bearer | `GenerateHypothesesRequest` | `GenerateHypothesesResponse` |
| `/hypotheses` | `GET` | Bearer | Query: `research_id?`, `domain?`, `category?`, `gap_id?`, `min_score?`, `review_status?`, `page`, `page_size` | `HypothesisListResponse` |
| `/hypotheses/{hypothesis_id}` | `GET` | Bearer | — | `HypothesisRecord` |
| `/research-gaps/{gap_id}/hypotheses` | `GET` | Bearer | — | `HypothesisRecord[]` |
| `/hypotheses/{hypothesis_id}/review` | `PATCH` | Bearer | `ReviewHypothesisRequest` | `HypothesisRecord` |
| `/hypotheses/{hypothesis_id}/refine` | `POST` | Bearer | `RefineHypothesisRequest` | `HypothesisRecord` |

Error responses: `401 Unauthorized`, `404 Not Found` (`HYPOTHESIS_NOT_FOUND`), `409 Conflict` (`INVALID_REVIEW_TRANSITION`), `422 Unprocessable Entity`.


---

## Module 08 — Scientific Reasoning & Mathematical Analysis Engine (`/api/v1/scientific-reasoning`)

All endpoints require Bearer JWT authentication (`Authorization: Bearer <token>`) and return camelCase JSON payloads.

- `POST /api/v1/scientific-reasoning/analyze`: Runs full scientific reasoning (symbolic, numerical, dimensional, uncertainty, sensitivity, constraint checks) on a hypothesis (`hypothesisId`) and/or explicit equations & variables, persists the `ScientificAnalysisRecord`, and returns `AnalysisSummaryResponse` (`201 Created`).
- `GET /api/v1/scientific-reasoning/analyses`: Lists persisted analyses with optional `hypothesisId`, `researchId`, `status`, `page`, and `pageSize` filters (`200 OK`).
- `GET /api/v1/scientific-reasoning/analyses/{analysis_id}`: Retrieves a persisted `ScientificAnalysisRecord` by ID (`200 OK`, `404` if not found).
- `POST /api/v1/scientific-reasoning/equations/evaluate`: Evaluates or symbolically transforms an expression (`simplify`, `expand`, `factor`, `differentiate`, `integrate`, `solve`, `evaluate`, `root`) using AST-whitelisted SymPy/numerical engines (`200 OK`).
- `POST /api/v1/scientific-reasoning/dimensional-analysis`: Checks SI dimensional consistency of an equation or expression given `variableUnits` (`200 OK`).
- `POST /api/v1/scientific-reasoning/sensitivity`: Computes local partial derivatives, normalized elasticities, and one-at-a-time perturbations around `nominalValues` (`200 OK`).
- `POST /api/v1/scientific-reasoning/statistics`: Runs deterministic statistical tests (`descriptive`, `pearson`, `spearman`, `linear_regression`, `ttest_ind`, `ttest_paired`) with assumption disclosures (`200 OK`).


---

## Module 09 — Experiment Design Engine (`/api/v1/experiments`)

All endpoints require Bearer JWT authentication (`Authorization: Bearer <token>`) and return camelCase JSON payloads.

- `POST /api/v1/experiments/design`: Generates candidate experiment designs from a Module 07 hypothesis (`hypothesisId`), optional Module 08 analyses (`mathematicalAnalysisIds`), and/or explicit variables/factors, persists them with `executionStatus = "PROPOSED_NOT_EXECUTED"`, and returns `DesignExperimentResponse` (`201 Created`).
- `GET /api/v1/experiments`: Lists persisted experiment designs with optional `hypothesisId`, `researchId`, `category`, `feasibilityStatus`, `status`, `safetyStatus`, `page`, and `pageSize` filters (`200 OK`).
- `GET /api/v1/experiments/{design_id}`: Retrieves a complete `ExperimentDesignRecord` (`200 OK`, `404` if not found).
- `POST /api/v1/experiments/compare`: Compares two or more `designIds` using explainable criteria (`200 OK`).
- `POST /api/v1/experiments/{design_id}/refine`: Creates a new incremented version (`version + 1`) preserving `versionHistory` and safety/review status (`200 OK`).
- `PATCH /api/v1/experiments/{design_id}/review`: Records authorized safety/ethical/regulatory review decisions (`reviewerCredentials` required for `APPROVED_BY_AUTHORIZED_REVIEWER`) (`200 OK`, `403`/`422` on missing credentials or invalid state transition).
- `GET /api/v1/hypotheses/{hypothesis_id}/experiments`: Lists experiment designs linked to a hypothesis (`200 OK`).


---

## Module 10 — Scientific Simulation Engine (`/api/v1/simulations`)

All endpoints require Bearer JWT authentication (`Authorization: Bearer <token>`) and enforce user ownership (`owner_id`).

- `POST /api/v1/simulations/models`: Registers a validated `SimulationModelSpec` (`201 Created`).
- `POST /api/v1/simulations`: Executes an algebraic, ODE (`euler`/`rk4`), discrete-time, Monte Carlo stochastic, or sweep simulation from `modelSpec`, `modelId`, Module 08 `mathematicalAnalysisId`, or Module 09 `experimentDesignId` (`201 Created`).
- `GET /api/v1/simulations`: Lists user-owned simulation jobs with optional `modelId`, `hypothesisId`, `experimentDesignId`, `category`, `status`, `page`, and `pageSize` filters (`200 OK`).
- `GET /api/v1/simulations/{simulation_id}`: Retrieves the full `SimulationJobRecord` (`200 OK`, `404` if not found/unauthorized).
- `GET /api/v1/simulations/{simulation_id}/results`: Retrieves paginated time-series coordinates and series (`runIndex`, `offset`, `limit`) (`200 OK`).
- `GET /api/v1/simulations/{simulation_id}/status`: Retrieves execution status and run progress counts (`200 OK`).
- `POST /api/v1/simulations/{simulation_id}/cancel`: Cancels an active non-terminal simulation job (`200 OK`, `409` if already terminal).
- `POST /api/v1/simulations/compare`: Compares compatible simulation runs (`200 OK`, `422` if incompatible units or disjoint outputs).
- `POST /api/v1/simulations/parameter-sweep`: Runs a bounded linear, logarithmic, or explicit parameter sweep (`201 Created`).
- `GET /api/v1/simulations/{simulation_id}/reproducibility`: Returns `ReproducibilityMetadata` (`modelHash`, `solverMethod`, `parameters`, `units`, `randomSeed`, `softwareVersions`) (`200 OK`).


---

## Module 11 — Scientific Criticism & Agent Debate Engine (`/api/v1/scientific-reviews`)

All endpoints require Bearer JWT authentication (`Authorization: Bearer <token>`) and enforce user ownership (`owner_id`).

- `POST /api/v1/scientific-reviews`: Creates a scientific review over a hypothesis, mathematical analysis, experiment design, simulation, or integrated target set (`autoRun=true` executes immediately) (`201 Created`).
- `POST /api/v1/scientific-reviews/{review_id}/run`: Executes independent reviewers, bounded debate rounds, consensus analysis, and final assessment (`200 OK`).
- `GET /api/v1/scientific-reviews`: Lists reviews with optional `targetType`, `targetId`, `status`, `readiness`, `page`, and `pageSize` filters (`200 OK`).
- `GET /api/v1/scientific-reviews/{review_id}`: Retrieves the full `ScientificReviewRecord` (`200 OK`, `404` if not found/unauthorized).
- `GET /api/v1/scientific-reviews/{review_id}/criticisms`: Lists criticisms with optional `reviewerRole`, `severity`, `category`, and `resolutionStatus` filters (`200 OK`).
- `POST /api/v1/scientific-reviews/{review_id}/criticisms/{criticism_id}/rebuttals`: Submits a rebuttal and evaluates resolution (`FULLY_RESOLVE`, `PARTIALLY_RESOLVE`, `NOT_RESOLVE`, `NEEDS_MORE_EVIDENCE`) (`201 Created`).
- `GET /api/v1/scientific-reviews/{review_id}/debate`: Returns bounded debate rounds and unresolved disagreements (`200 OK`).
- `GET /api/v1/scientific-reviews/{review_id}/assessment`: Returns `FinalAssessment` and readiness recommendation (`200 OK`, `409` if not yet run).
- `PATCH /api/v1/scientific-reviews/{review_id}/human-review`: Records an authorized human review decision using the authenticated user's identity (`200 OK`).
- `POST /api/v1/scientific-reviews/{review_id}/reassess`: Re-runs review at `version + 1`, preserving audit history (`200 OK`).


---

## Module 12 — Scientific Validation Engine (`/api/v1/validations`)

All endpoints require Bearer JWT authentication (`Authorization: Bearer <token>`) and enforce user ownership (`owner_id`).

- `POST /api/v1/validations`: Creates a scoped validation run across any combination of claims, hypotheses, mathematical analyses, statistical data, experiment designs, simulations, and Module 11 reviews (`autoRun=true` executes immediately) (`201 Created`).
- `POST /api/v1/validations/{validation_id}/run`: Executes the requested validation levels (`STRUCTURAL`, `PROVENANCE`, `EVIDENCE`, `MATHEMATICAL`, `STATISTICAL`, `EXPERIMENTAL`, `SIMULATION`, `REPRODUCIBILITY`) (`200 OK`).
- `GET /api/v1/validations`: Lists validation runs with optional `targetType`, `targetId`, `recommendation`, `status`, `page`, and `pageSize` filters (`200 OK`).
- `GET /api/v1/validations/{validation_id}`: Retrieves the full `ValidationRunRecord` (`200 OK`, `404` if not found/unauthorized).
- `GET /api/v1/validations/{validation_id}/results`: Lists individual `CriterionResult`s with optional `level`, `criterionId`, `status`, and `severity` filters (`200 OK`).
- `GET /api/v1/validations/{validation_id}/status`: Retrieves run status, evaluated criterion count, and overall recommendation (`200 OK`).
- `PATCH /api/v1/validations/{validation_id}/review`: Records an authorized human validation decision using the authenticated user's identity (`200 OK`).
- `POST /api/v1/validations/compare`: Compares two or more validation runs (`200 OK`).
- `POST /api/v1/validations/{validation_id}/revalidate`: Creates an incremented revalidation run (`version + 1`) and marks the prior run `SUPERSEDED` (`201 Created`).
- `GET /api/v1/validation-targets/{target_type}/{target_id}/history`: Lists validation history for a specific target (`200 OK`).


---

## Module 13 — Scientific Reporting Engine (`/api/v1/reports`)

All endpoints require Bearer JWT authentication (`Authorization: Bearer <token>`) and enforce user ownership (`owner_id`).

- `POST /api/v1/reports/generate`: Collects authorized records from Modules 06–12, formats citations, generates tables and PNG/SVG figures, validates consistency, and persists a `ScientificReportRecord` (`201 Created`).
- `GET /api/v1/reports`: Lists reports with optional `category`, `status`, `domain`, `page`, and `pageSize` filters (`200 OK`).
- `GET /api/v1/reports/{report_id}`: Retrieves a complete `ScientificReportRecord` (`200 OK`, `404` if not found/unauthorized).
- `PATCH /api/v1/reports/{report_id}/sections/{section_id}`: Updates a draft section, increments `version`, records `versionHistory`, and re-validates (`200 OK`).
- `POST /api/v1/reports/{report_id}/validate`: Runs structural, citation, and scientific-consistency validation (`200 OK`).
- `POST /api/v1/reports/{report_id}/export`: Renders and persists an export in `markdown`, `html`, `pdf`, `docx`, or `json` (`201 Created`).
- `GET /api/v1/reports/{report_id}/exports/{export_id}`: Downloads an authorized export file (`200 OK`).
- `GET /api/v1/reports/{report_id}/versions`: Lists report version history (`200 OK`).
- `GET /api/v1/reports/{report_id}/versions/compare`: Compares two report versions (`200 OK`).
- `PATCH /api/v1/reports/{report_id}/review`: Records human export-review status using the authenticated user's identity (`200 OK`).
