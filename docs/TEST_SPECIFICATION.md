# Test Specification — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)  
**Test Tooling:** `pytest`, `pytest-asyncio`, `httpx` (Backend) | `vitest`, `@testing-library/react`, `jsdom` (Frontend)

---

## 1. Testing Strategy & Rules

1. **No External API Dependency in Unit Tests:** OpenAI, Nominatim, and OSRM MUST be mocked or injected via fake providers in unit & integration tests so CI runs offline, deterministically, and without cost.
2. **Real Deterministic Spatial Tests:** Shapely + `pyproj` (`EPSG:32642`) spatial scoring MUST be tested with real Karachi GPS coordinates and real meter distances (never mocked math).
3. **Database Isolation:** Unit/API integration tests use an isolated SQLite test DB (with spatial service abstraction) or ephemeral test PostgreSQL schema, rolled back per test.
4. **Module Gate:** Every implementation step in `IMPLEMENTATION_PLAN.md` requires passing tests before advancing.

---

## 2. Backend Test Suite (`backend/tests/`)

### 2.1 Unit Tests (`tests/unit/`)
- **`test_spatial_risk.py`**
  - Verify exact meter distance from Karachi corridor LineString (`Shahrah-e-Faisal`) to Point (`Nursery Flyover`) vs an off-corridor Point (`> 250m`).
  - Verify severity base weights (`critical > high > medium > low`), verification weights (`verified > unverified`), recency decay tiers, and vehicle profile multipliers (`flooding` hits `motorcycle`/`passenger_car` harder than `heavy_truck`).
  - Verify route ranking puts hazard-free alternative Rank 1 over shorter flooded route.
  - Verify `risk_score` caps at `100.0`.
  - Verify status assignment: empty hazards -> `no_reported_hazards_found`; critical unverified hazard -> `requires_human_verification`.
- **`test_citation_validator.py`**
  - Valid cited `chunk_id` resolves metadata from retrieval map and preserves `filename` + `page_number`.
  - Fabricated `chunk_id` or altered page number is stripped/corrected deterministically.
  - Empty retrieval (`score < 0.35`) returns explicit unverified-guidance message and `rag_sufficient=False`.
- **`test_verification_guardrails.py`**
  - Prohibited phrases (`"completely safe"`, `"100% safe"`, `"guaranteed safe"`) are caught and rejected/sanitized.
  - Simulated or unverified hazards trigger mandatory `verification_warnings`.
- **`test_geocoder_hybrid.py`**
  - Exact Karachi gazetteer matches (`"Teen Talwar"`, `"JPMC"`) resolve without hitting Nominatim.
  - Ambiguous queries return `ambiguous=True` with multiple candidates.
- **`test_pdf_chunking.py`**
  - Generated multi-page test PDF via `pymupdf` extracts exact per-page chunks with `1`-indexed `page_number` metadata.
  - Empty/image-only PDF raises `ValidationDomainError` (`422`).

### 2.2 Multi-Agent LangGraph Tests (`tests/unit/test_langgraph_supervisor.py`)
- **Route Assessment Happy Path (Mocked LLM + Mocked OSRM + Fake Chroma):**
  - Verifies Supervisor executes `location_verification` -> parallel (`route_planning`, `rag_knowledge`) -> `risk_assessment` -> `verification`.
  - Verifies `agent_step_logs` records all nodes and parallel group.
- **Ambiguous Location HITL Interrupt & Resume:**
  - Graph pauses at `human_clarification_node` returning `interrupt` payload; resuming with `Command(resume=...)` completes workflow without duplicating prior steps.
- **OSRM Outage Handling:**
  - OSRM raising `ExternalServiceUnavailableError` routes cleanly to `verification_node` returning `insufficient_information` (zero invented routes).

### 2.3 API Integration Tests (`tests/integration/`)
- `test_health_and_dashboard.py`: `GET /api/v1/health`, `GET /api/v1/dashboard/summary`.
- `test_hazards_api.py`: Intake -> HITL resume -> verify/reject/resolve lifecycle + `hazard_verification_events` audit creation + `is_simulated` filtering.
- `test_knowledge_api.py`: Multipart PDF upload -> duplicate SHA-256 `409` rejection -> chunk listing -> search -> delete cleanup.
- `test_routes_api.py`: `POST /api/v1/routes/assess` -> `GET /api/v1/routes/assessments/{id}` -> Markdown/JSON export.

---

## 3. Frontend Test Suite (`frontend/src/**/*.test.tsx`)

- **`HazardMap.test.tsx`**: Renders Leaflet container mock, markers per hazard, distinguishes simulated badge.
- **`RouteAnalysisPage.test.tsx`**: Submits Origin/Destination & vehicle profile, renders ranked routes with `"No reported hazards found in available data"` or `"Reported hazard detected"`, never displays forbidden `"safe"` claims.
- **`KnowledgeBasePage.test.tsx`**: Validates PDF file type selection, renders document list and page citation badges.
- **`IncidentsPage.test.tsx`**: Triggers verify/resolve action mutation and updates filtered list.
- **`AgentActivityPage.test.tsx`**: Renders ordered Supervisor & specialist step timeline and parallel branch indicators.

---

## 4. Acceptance Criteria Verification Checklist

Before declaring MVP complete, ALL of the following end-to-end checks must pass:
1. `pytest` backend suite passes 100% with zero skipped assertions.
2. `npm test` (Vitest) frontend suite passes 100% and `npm run build` (`tsc && vite build`) passes with zero TypeScript errors.
3. Docker Compose boots `postgres` (PostGIS), `backend`, `frontend`, and `osrm` cleanly; Alembic migrations apply cleanly; Karachi seed script populates realistic `is_simulated=true` incidents.
4. Manual/E2E verification of all 8 Command Center modules against live APIs.

