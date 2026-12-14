# Low-Level Design (LLD) — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)

---

## 1. Repository Directory Structure

```text
SafeRoute AI/
├── AGENTS.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── docs/
│   ├── PRD.md
│   ├── TRD.md
│   ├── HLD.md
│   ├── LLD.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_SPECIFICATION.md
│   ├── AGENT_SPECIFICATIONS.md
│   ├── RAG_SPECIFICATION.md
│   ├── ROUTING_SPECIFICATION.md
│   ├── TEST_SPECIFICATION.md
│   ├── IMPLEMENTATION_PLAN.md
│   └── ARCHITECTURE_DECISIONS.md
├── scripts/
│   ├── setup_osrm_karachi.ps1
│   ├── setup_osrm_karachi.sh
│   └── seed_karachi_demo.py
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── logging.py
│   │   │   ├── database.py
│   │   │   └── exceptions.py
│   │   ├── models/
│   │   │   ├── base.py
│   │   │   ├── hazard.py
│   │   │   ├── knowledge.py
│   │   │   ├── route_assessment.py
│   │   │   └── agent_trace.py
│   │   ├── schemas/
│   │   │   ├── common.py
│   │   │   ├── hazard.py
│   │   │   ├── knowledge.py
│   │   │   ├── route.py
│   │   │   └── agent.py
│   │   ├── services/
│   │   │   ├── geocoding/
│   │   │   │   ├── base.py
│   │   │   │   ├── karachi_gazetteer.py
│   │   │   │   ├── nominatim.py
│   │   │   │   └── hybrid.py
│   │   │   ├── routing/
│   │   │   │   ├── base.py
│   │   │   │   └── osrm_client.py
│   │   │   ├── spatial_risk.py
│   │   │   ├── rag_service.py
│   │   │   ├── citation_validator.py
│   │   │   ├── hazard_service.py
│   │   │   └── dashboard_service.py
│   │   ├── agents/
│   │   │   ├── state.py
│   │   │   ├── supervisor.py
│   │   │   ├── graph.py
│   │   │   ├── trace_logger.py
│   │   │   └── nodes/
│   │   │       ├── hazard_detection.py
│   │   │       ├── location_verification.py
│   │   │       ├── rag_knowledge.py
│   │   │       ├── route_planning.py
│   │   │       ├── risk_assessment.py
│   │   │       └── verification.py
│   │   └── api/
│   │       ├── deps.py
│   │       └── v1/
│   │           ├── router.py
│   │           ├── health.py
│   │           ├── dashboard.py
│   │           ├── hazards.py
│   │           ├── routes.py
│   │           ├── knowledge.py
│   │           └── agents.py
│   └── tests/
│       ├── conftest.py
│       ├── unit/
│       └── integration/
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css
        ├── lib/
        │   ├── api.ts
        │   ├── queryKeys.ts
        │   └── utils.ts
        ├── types/
        │   └── index.ts
        ├── hooks/
        │   ├── useDashboard.ts
        │   ├── useHazards.ts
        │   ├── useRouteAssessment.ts
        │   ├── useKnowledge.ts
        │   └── useAgentRuns.ts
        ├── components/
        │   ├── ui/               # shadcn/ui primitives
        │   ├── layout/           # AppShell, Sidebar, TopStatusBar
        │   ├── map/              # HazardMap, RouteLayer, MapPicker
        │   ├── hazards/          # HazardForm, IncidentTable, VerificationDrawer
        │   ├── routes/           # RouteAnalysisPanel, RouteComparisonCard
        │   ├── agents/           # AgentTimeline, StepDetailDrawer, InterruptModal
        │   └── knowledge/        # PdfUploadCard, DocumentTable, RagSearchConsole
        └── pages/
            ├── DashboardPage.tsx
            ├── MapPage.tsx
            ├── ReportHazardPage.tsx
            ├── RouteAnalysisPage.tsx
            ├── AgentActivityPage.tsx
            ├── KnowledgeBasePage.tsx
            ├── IncidentsPage.tsx
            └── ReportsPage.tsx
```

---

## 2. Canonical Shared Domain Enums

Every layer (SQLAlchemy, Pydantic, LangGraph, TypeScript) MUST share these exact enum values:

- **`HazardType`**: `flooding` | `accident` | `road_blockage` | `construction` | `pothole_damage` | `fallen_tree` | `other`
- **`HazardSeverity`**: `low` | `medium` | `high` | `critical`
- **`VerificationStatus`**: `unverified` | `verified` | `rejected` | `needs_clarification`
- **`LifecycleStatus`**: `active` | `resolved` | `expired`
- **`VehicleProfile`**: `passenger_car` | `ambulance` | `heavy_truck` | `motorcycle`
- **`AssessmentStatus`**: `reported_hazard_detected` | `no_reported_hazards_found` | `insufficient_information` | `requires_human_verification`
- **`RiskLevel`**: `low` | `moderate` | `high` | `critical` | `undetermined`
- **`KnowledgeCategory`**: `road_safety_guidelines` | `traffic_regulations` | `flood_safety_guidelines` | `emergency_response_procedures` | `road_infrastructure_docs` | `emergency_vehicle_guidelines`
- **`WorkflowMode`**: `hazard_intake` | `route_assessment`
- **`WorkflowRunStatus`**: `running` | `waiting_human` | `completed` | `failed`

---

## 3. Core Service Interfaces & Error Handling

### 3.1 Exception Hierarchy (`app/core/exceptions.py`)
- `SafeRouteError` (base domain exception)
  - `ResourceNotFoundError` -> HTTP `404`
  - `ValidationDomainError` -> HTTP `422`
  - `DuplicateDocumentError` -> HTTP `409`
  - `ExternalServiceUnavailableError` (OSRM, Nominatim, OpenAI timeout/error) -> HTTP `503` with structured `service_name` and `retryable` flag
  - `SafetyPolicyViolationError` (internal guard if verification rejects ungrounded output) -> logged + downgraded to `requires_human_verification`

### 3.2 Request Lifecycle & Correlation IDs
- Middleware assigns `X-Request-ID` (UUIDv4) to every HTTP request and binds it into `structlog` / Python `logging` context.
- Every LangGraph invocation creates an `agent_runs` record with `thread_id`, `request_id`, `workflow_mode`, and logs each specialist execution into `agent_step_logs` via `TraceLogger`.

### 3.3 Frontend State & Data Flow
- `TanStack Query` owns all server state (`hazards`, `dashboard`, `knowledgeDocs`, `agentRuns`, `routeAssessments`).
- After any `hazard` mutation (create, verify, resolve) or `resume` interrupt, invalidate `['hazards']`, `['dashboard']`, and `['agentRuns']`.
- Interactive Map (`HazardMap.tsx`) supports three reusable modes:
  1. `monitor`: Full interactive hazard + filter view.
  2. `pin_picker`: Click map to set hazard/origin/destination coordinates.
  3. `route_comparison`: Renders up to 3 candidate route GeoJSON `LineString`s with distinct colors by `risk_level` plus highlighted intersecting hazard markers and buffer rings.

