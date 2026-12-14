# Implementation Plan — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)  
**Workflow Rule:** For every phase/module: Read Spec -> Identify Dependencies -> Confirm Plan -> Implement Module -> Write Tests -> Run Tests -> Update Docs if needed.

---

## Phase 1: Project Scaffolding & Infrastructure
- **Specs to Read:** `TRD.md`, `LLD.md`, `DATABASE_SCHEMA.md`
- **Deliverables:**
  - Root `.env.example`, `.gitignore`, `docker-compose.yml` (`postgres`, `osrm`, `backend`, `frontend`).
  - `scripts/setup_osrm_karachi.ps1` and `.sh` (downloads Pakistan/Sindh OSM extract & prepares OSRM MLD files).
  - `backend/pyproject.toml`, `backend/app/core/config.py`, `logging.py`, `exceptions.py`, `database.py`, `main.py`.
  - `frontend/` initialized via Vite + React + TypeScript + Tailwind v4 + shadcn/ui + React Leaflet + TanStack Query + Axios.
- **Verification:** `docker compose config` valid; FastAPI `/api/v1/health` responds `200`; Vite dev server builds cleanly.

## Phase 2: Database Models, Alembic Migrations & Karachi Seed Data
- **Specs to Read:** `DATABASE_SCHEMA.md`, `LLD.md`
- **Deliverables:**
  - SQLAlchemy 2.x models (`hazard.py`, `knowledge.py`, `route_assessment.py`, `agent_trace.py`) + Pydantic v2 schemas.
  - Alembic initial migration enabling `postgis` and creating all 8 tables + GiST indexes.
  - `scripts/seed_karachi_demo.py`: Seeds 12–15 realistic Karachi hazards (`is_simulated=true`) across Shahrah-e-Faisal, Clifton/Teen Talwar, Korangi Causeway, Mauripur Road, University Road, Nagan Chowrangi, I.I. Chundrigar Road, etc.
- **Verification:** `alembic upgrade head` passes; seed script is idempotent; unit tests verify model constraints.

## Phase 3: Deterministic Core Services (Geocoding, OSRM, Spatial Risk)
- **Specs to Read:** `ROUTING_SPECIFICATION.md`, `TEST_SPECIFICATION.md`
- **Deliverables:**
  - `HybridKarachiGeocoder` (`karachi_gazetteer.py` + `nominatim.py`).
  - `OSRMClient` (`osrm_client.py`) with GeoJSON parsing & timeout handling.
  - `SpatialRiskEngine` (`spatial_risk.py`) using `pyproj` (`EPSG:32642`) + Shapely `2.2.0` implementing exact penalty/ranking formulas.
- **Verification:** `pytest tests/unit/test_spatial_risk.py tests/unit/test_geocoder_hybrid.py` passes 100%.

## Phase 4: RAG Knowledge Base Service & API
- **Specs to Read:** `RAG_SPECIFICATION.md`, `API_SPECIFICATION.md`
- **Deliverables:**
  - PDF ingestion pipeline (`pymupdf` page-by-page extraction, cleaning, `RecursiveCharacterTextSplitter`, OpenAI embeddings, `langchain_chroma.Chroma`).
  - `CitationValidator` enforcing zero fabricated references.
  - `/api/v1/knowledge/*` endpoints + optional seeded sample Karachi flood/traffic safety PDFs.
- **Verification:** `pytest tests/unit/test_pdf_chunking.py tests/unit/test_citation_validator.py tests/integration/test_knowledge_api.py`.

## Phase 5: LangGraph Supervisor & 6 Specialist Agents
- **Specs to Read:** `AGENT_SPECIFICATIONS.md`, `API_SPECIFICATION.md`
- **Deliverables:**
  - `SafeRouteState`, `supervisor_node`, 6 specialist nodes (`hazard_detection`, `location_verification`, `rag_knowledge`, `route_planning`, `risk_assessment`, `verification`), `human_clarification_node` (`interrupt` / `Command(resume=...)`).
  - `TraceLogger` persisting every step & parallel branch into `agent_runs` and `agent_step_logs`.
  - `/api/v1/hazards/*`, `/api/v1/routes/*`, `/api/v1/agents/*`, `/api/v1/dashboard/summary` endpoints.
- **Verification:** `pytest tests/unit/test_langgraph_supervisor.py tests/unit/test_verification_guardrails.py tests/integration/`.

## Phase 6: Frontend Command Center Shell, Map & Core Views
- **Specs to Read:** `HLD.md`, `PRD.md`, `API_SPECIFICATION.md`
- **Deliverables:**
  - Dark-slate Operations Command Center layout (`AppShell`, `Sidebar`, `TopStatusBar`).
  - **Module 1:** Operations Dashboard (`DashboardPage.tsx`).
  - **Module 2:** Interactive Hazard Map (`MapPage.tsx`, reusable `HazardMap.tsx` with Karachi defaults, marker clustering/severity colors, GeoJSON routes).
  - **Module 3 & 7:** Road Hazard Reporting (`ReportHazardPage.tsx` + HITL disambiguation modal) & Incident Management (`IncidentsPage.tsx` + verify/resolve audit drawer).

## Phase 7: Frontend Route Analysis, Agent Center, KB & Reports
- **Specs to Read:** `HLD.md`, `PRD.md`, `AGENT_SPECIFICATIONS.md`, `RAG_SPECIFICATION.md`
- **Deliverables:**
  - **Module 4:** Route Analysis (`RouteAnalysisPage.tsx` with Origin/Dest picker, vehicle selector, candidate comparison, hazard match breakdown).
  - **Module 5:** Agent Activity Center (`AgentActivityPage.tsx` showing Supervisor orchestration & parallel node timeline).
  - **Module 6:** RAG Knowledge Base Management (`KnowledgeBasePage.tsx` with PDF upload, chunk viewer, citation search console).
  - **Module 8:** Route Assessment Reports (`ReportsPage.tsx` with Markdown/JSON export & verification warnings).
- **Verification:** `vitest` suite + `tsc --noEmit` + `vite build`.

## Phase 8: End-to-End Integration, Verification & Polish
- **Specs to Read:** `TEST_SPECIFICATION.md`, `PRD.md`
- **Deliverables:**
  - Full Docker Compose smoke test (Karachi demo walkthrough: hazard intake with HITL -> incident verification -> PDF upload -> ambulance route assessment -> report export -> Agent Activity inspection).
  - Final documentation sync check (`README.md` quickstart).

