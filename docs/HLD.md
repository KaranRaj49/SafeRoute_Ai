# High-Level Design (HLD) — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)

---

## 1. System Context & Architectural Overview

SafeRoute AI is organized into a clean, three-tier + AI orchestration architecture operating as a **Road Operations Command Center**:

1. **Presentation Layer (React + TypeScript + Vite + Tailwind + shadcn/ui + React Leaflet):**
   - Renders the 8 Operations Command Center modules.
   - Communicates exclusively via REST + Server-Sent Events (SSE) / polling to the FastAPI backend.
2. **Application & Orchestration Layer (FastAPI + LangGraph Supervisor + Deterministic Engines):**
   - Exposes versioned `/api/v1` endpoints.
   - Executes the **LangGraph `StateGraph` Supervisor** coordinating 6 specialist agents and human-in-the-loop interrupts.
   - Runs deterministic spatial risk computation (`Shapely` + `pyproj` / `PostGIS`) and RAG retrieval (`ChromaDB`).
3. **Data & External Services Layer:**
   - **PostgreSQL 16 + PostGIS 3.4:** Source of truth for hazard reports, verification audits, route assessments, knowledge document metadata, and agent execution traces.
   - **ChromaDB:** Persistent vector database for chunked PDF embeddings and metadata filtering.
   - **OSRM Backend:** Road network graph routing engine providing candidate GeoJSON routes.
   - **Geocoding Providers:** Local Karachi Gazetteer + Nominatim OSM API.
   - **OpenAI API:** Structured LLM reasoning & text embeddings.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    User["Operator / Driver / Dispatcher (Browser)"] --> UI["React + Vite + Leaflet Command Center"]

    UI -->|"REST / SSE (Axios + TanStack Query)"| API["FastAPI Backend (/api/v1)"]

    subgraph Backend["FastAPI Application & AI Core"]
        API --> Auth["Request Validation & Error Middleware"]
        API --> HazardSvc["Incident Management Service"]
        API --> RAGSvc["RAG Ingestion & Retrieval Service"]
        API --> GeoSvc["Geocoding & OSRM Client Service"]
        API --> SpatialSvc["Deterministic Spatial Risk Engine (Shapely/UTM)"]
        API --> Graph["LangGraph Supervisor StateGraph"]

        subgraph Specialists["6 Specialist Agent Nodes + HITL"]
            S1["1. Hazard Detection Agent"]
            S2["2. Location Verification Agent"]
            S3["3. RAG Road Knowledge Agent"]
            S4["4. Route Planning Agent"]
            S5["5. Risk Assessment Agent"]
            S6["6. Verification Agent"]
            HITL["Human Clarification Interrupt"]
        end

        Graph --> Specialists
        S2 --> GeoSvc
        S3 --> RAGSvc
        S4 --> GeoSvc
        S5 --> SpatialSvc
    end

    HazardSvc --> PG[("PostgreSQL 16 + PostGIS 3.4")]
    SpatialSvc --> PG
    Graph --> PG
    RAGSvc --> Chroma[("ChromaDB Vector Store")]
    RAGSvc --> OpenAI["OpenAI Embeddings & Chat API"]
    Specialists --> OpenAI
    GeoSvc --> OSRM["OSRM Routing Engine (Docker)"]
    GeoSvc --> OSM["Nominatim OSM + Karachi Gazetteer"]
```

---

## 3. Core End-to-End Workflows

### 3.1 Road Hazard Intake Workflow
1. User submits natural-language text, optional structured fields, and/or map coordinates via **Road Hazard Reporting**.
2. FastAPI creates a workflow `thread_id` and invokes the LangGraph Supervisor (`mode="hazard_intake"`).
3. **Hazard Detection Agent** parses hazard type, severity, passability, and missing info.
4. **Location Verification Agent** resolves location text to `(lat, lng)` or validates submitted coordinates against Karachi bounds.
5. If location is ambiguous OR critical data is missing, the graph triggers `interrupt()` returning candidates/questions to the UI.
6. User confirms or clarifies via UI -> FastAPI resumes graph via `Command(resume=...)`.
7. **Verification Agent** checks consistency and assigns initial `verification_status = "unverified"` (unless operator immediately verifies).
8. Hazard is persisted to `hazard_reports` in PostgreSQL/PostGIS and appears on the **Interactive Hazard Map** and **Incident Management** queue.

### 3.2 Intelligent Route Assessment Workflow
1. User specifies Origin, Destination, and Vehicle Profile (`passenger_car`, `ambulance`, `heavy_truck`, `motorcycle`).
2. FastAPI creates `route_assessment_requests` row and invokes LangGraph Supervisor (`mode="route_assessment"`).
3. **Location Verification Agent** resolves & validates both Origin and Destination (pausing via `interrupt()` if ambiguous).
4. Once both endpoints are verified, Supervisor dispatches **parallel fan-out**:
   - **Route Planning Agent:** Calls OSRM `/route/v1/driving/...?alternatives=3&overview=full&geometries=geojson&steps=true`.
   - **RAG Road Knowledge Agent:** Queries ChromaDB for safety/flood/emergency/vehicle regulations relevant to the vehicle profile and corridor context.
5. **Risk Assessment Agent:**
   - Queries active hazards in PostgreSQL within the route corridor bounding box.
   - Runs deterministic **Spatial Risk Engine** (UTM projection / PostGIS meter distance + time decay + verification weight + severity weight).
   - Computes `risk_score` (0–100), `assessment_status`, and ranks candidate routes.
   - Generates concise human-readable explanation grounded in the matched hazards.
6. **Verification Agent:**
   - Audits completeness (OSRM succeeded? RAG citations valid against actual retrieved chunks? Any forbidden safety overclaims?).
   - Appends mandatory disclaimers when hazards are unverified or KB coverage is partial.
7. Supervisor compiles the final structured `RouteAssessmentReport`, persists candidates/report/agent traces, and returns the result to **Route Analysis** & **Route Assessment Reports**.

### 3.3 RAG Knowledge Base Management Workflow
1. Operator uploads PDF with category tag (`flood_safety_guidelines`, etc.).
2. Backend validates MIME/size, computes SHA-256 deduplication hash, saves file to `UPLOAD_DIR`.
3. PyMuPDF extracts text per page, cleans headers/whitespace, splits with `RecursiveCharacterTextSplitter` preserving `(document_id, filename, category, page_number, chunk_index)`.
4. OpenAI Embeddings vectorize chunks into ChromaDB collection `road_safety_kb`.
5. Metadata is stored in PostgreSQL `knowledge_documents` for listing, filtering, inspection, and deletion.

---

## 4. UI Navigation & Command Center Layout

The frontend uses a persistent left command rail + top operational status bar + workspace canvas:

| Module | Route | Primary Purpose |
| :--- | :--- | :--- |
| **1. Operations Dashboard** | `/` | KPI cards, Karachi hazard breakdown, recent assessments, subsystem health indicators. |
| **2. Interactive Hazard Map** | `/map` | Full-viewport Leaflet map with hazard layers, route GeoJSON overlays, severity/status filters. |
| **3. Road Hazard Reporting** | `/report` | Split view: natural-language/structured form + click-to-pin map + HITL clarification modal. |
| **4. Route Analysis** | `/routes` | Origin/Destination input & map picking, vehicle profile, live agent status, ranked route cards + map comparison. |
| **5. Agent Activity Center** | `/agents` | Select any workflow run; view LangGraph node timeline, parallel execution lanes, latencies, and JSON payloads. |
| **6. RAG Knowledge Base** | `/knowledge` | PDF uploader, document registry, chunk/page inspector, semantic search & citation tester. |
| **7. Incident Management** | `/incidents` | Operational triage table (verify, reject, resolve, reopen, simulated filter, audit log drawer). |
| **8. Route Assessment Reports** | `/reports` | Printable/exportable dossier of saved route assessments, evidence tables, RAG citations, and verification caveats. |

---

## 5. Deployment Topology (Docker Compose)

- `frontend`: Vite dev server (dev) / Nginx static build (prod) on port `5173`.
- `backend`: FastAPI + Uvicorn on port `8000` (shared volumes for `./data/uploads` and `./data/chroma`).
- `postgres`: `postgis/postgis:16-3.4` on port `5432` with persistent volume `pgdata`.
- `osrm`: `ghcr.io/project-osrm/osrm-backend` on port `5000` mounting pre-built `./osrm-data` (Karachi/Sindh graph).

