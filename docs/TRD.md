# Technical Requirements Document (TRD) — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)  
**Target Runtime:** Python 3.12+ (Backend), Node.js 22 LTS (Frontend), Docker Compose (Local & Demo Orchestration)

---

## 1. Verified Technology Stack & Dependency Matrix

All package selections and imports are verified against current stable releases (2026) and must remain pinned consistently in `backend/pyproject.toml` and `frontend/package.json`.

### 1.1 Backend & AI Stack (Python >= 3.11, target 3.12)

| Layer | Package | Target Version | Official API / Import Notes |
| :--- | :--- | :--- | :--- |
| Web Framework | `fastapi` | `>=0.165.0,<0.170.0` | Lifespan context manager (`@asynccontextmanager`); native Pydantic v2 validation. |
| ASGI Server | `uvicorn[standard]` | `>=0.34.0` | Async worker execution. |
| Data Validation | `pydantic`, `pydantic-settings` | `>=2.14.0,<3.0.0` | `BaseModel`, `ConfigDict(from_attributes=True)`, `BaseSettings`. |
| ORM & Spatial DB | `sqlalchemy`, `geoalchemy2`, `psycopg[binary]` | `sqlalchemy>=2.1.0`, `geoalchemy2>=0.21.0` | SQLAlchemy 2.x mapped classes (`DeclarativeBase`, `Mapped`, `mapped_column`); `geoalchemy2.Geography` / `Geometry`. |
| Migrations | `alembic` | `>=1.20.0` | Autogenerate configured with GeoAlchemy2 spatial type helpers. |
| Spatial Geometry | `shapely`, `pyproj` | `shapely>=2.2.0`, `pyproj>=3.7.0` | `LineString`, `Point`, `from_geojson`, `to_geojson`, `distance`; `pyproj.Transformer` (`EPSG:4326 -> EPSG:32642` UTM Zone 42N). |
| Multi-Agent Graph | `langgraph`, `langgraph-checkpoint-postgres` | `langgraph>=1.2.25` | `from langgraph.graph import StateGraph, START, END`; `from langgraph.types import interrupt, Command, Send`. |
| LLM Integration | `langchain`, `langchain-openai` | `langchain>=1.5.3`, `langchain-openai>=1.8.8` | `ChatOpenAI(...).with_structured_output(Schema)`, `OpenAIEmbeddings(model="text-embedding-3-small")`. |
| RAG & Vector Store | `langchain-chroma`, `chromadb`, `langchain-text-splitters` | `langchain-chroma>=1.2.0`, `chromadb>=1.5.9` | `from langchain_chroma import Chroma`; `RecursiveCharacterTextSplitter`. |
| PDF Parsing | `pymupdf` | `>=2.2.0` | **Use modern import `import pymupdf`** (never legacy `fitz`). |
| HTTP Client | `httpx` | `>=0.28.0` | Async calls to OSRM and Nominatim + FastAPI `AsyncClient` testing. |
| Testing & Quality | `pytest`, `pytest-asyncio`, `ruff`, `mypy` | Latest stable | Isolated SQLite/spatial mock unit tests + Postgres/HTTPX integration tests. |

### 1.2 Frontend Stack (Node 22 LTS + TypeScript 5.x)

| Layer | Package | Notes |
| :--- | :--- | :--- |
| Build & Framework | `react` (`^19.x`), `react-dom`, `vite`, `typescript` | Strict TypeScript (`"strict": true`). |
| Styling & UI | `tailwindcss` (`^4.x`), `@tailwindcss/vite`, `shadcn/ui`, `lucide-react` | `@import "tailwindcss";` in `src/index.css`; `@/*` path alias in `vite.config.ts` & `tsconfig.json`. |
| Mapping | `leaflet`, `react-leaflet`, `@types/leaflet` | Import `leaflet/dist/leaflet.css`; fix bundled marker asset URLs cleanly; GeoJSON layers for routes. |
| Server State & HTTP | `@tanstack/react-query`, `axios` | Typed API client in `src/lib/api.ts`; centralized query keys & invalidation. |
| Testing | `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom` | Component & hook unit tests with mocked API responses. |

### 1.3 Infrastructure & External Services

| Component | Image / Service | Purpose |
| :--- | :--- | :--- |
| Primary DB | `postgis/postgis:16-3.4` | PostgreSQL 16 + PostGIS 3.4 for spatial incident queries and LangGraph persistence. |
| Routing Engine | `ghcr.io/project-osrm/osrm-backend:latest` | Local Karachi/Pakistan OSRM routing server (`car.lua` profile, MLD or CH algorithm). |
| Vector Store | ChromaDB (embedded PersistentClient or Chroma HTTP container) | Persistent vector storage at `./data/chroma` (or dedicated container). |
| Geocoding | Nominatim (OSM) + Karachi Local Gazetteer | Rate-limited (`1 req/s`, custom `User-Agent`) OSM geocoding with deterministic Karachi landmark fallback. |
| LLM & Embeddings | OpenAI API (`gpt-4o-mini` / `gpt-4.1` configurable via env, `text-embedding-3-small`) | Structured agent reasoning & embeddings. |

---

## 2. Environment Variables & Configuration Contract (`.env.example`)

Secrets MUST NEVER be committed. Every config value is typed via Pydantic `Settings`.

```dotenv
# === Application ===
APP_ENV=development
APP_NAME=SafeRoute AI
LOG_LEVEL=INFO
CORS_ORIGINS=["http://localhost:5173"]

# === Database (PostgreSQL + PostGIS) ===
DATABASE_URL=postgresql+psycopg://saferoute:saferoute_dev@postgres:5432/saferoute_db
TEST_DATABASE_URL=sqlite+pysqlite:///./test_saferoute.db

# === OpenAI ===
OPENAI_API_KEY=sk-replace-with-your-key
OPENAI_CHAT_MODEL=gpt-4o-mini
OPENAI_SUPERVISOR_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small

# === RAG / ChromaDB ===
CHROMA_PERSIST_DIR=/app/data/chroma
CHROMA_COLLECTION_NAME=road_safety_kb
RAG_CHUNK_SIZE=900
RAG_CHUNK_OVERLAP=150
RAG_TOP_K=5
RAG_MIN_RELEVANCE_SCORE=0.35
UPLOAD_DIR=/app/data/uploads
MAX_UPLOAD_MB=25

# === Routing & Geocoding ===
OSRM_BASE_URL=http://osrm:5000
OSRM_TIMEOUT_SECONDS=10.0
GEOCODER_PROVIDER=hybrid_karachi
NOMINATIM_BASE_URL=https://nominatim.openstreetmap.org
NOMINATIM_USER_AGENT=SafeRouteAI/1.0 (contact@saferoute.local)
DEFAULT_CITY_CENTER_LAT=24.8607
DEFAULT_CITY_CENTER_LNG=67.0011

# === Frontend (Vite) ===
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_DEFAULT_MAP_LAT=24.8607
VITE_DEFAULT_MAP_LNG=67.0011
VITE_DEFAULT_MAP_ZOOM=12
```

---

## 3. Technical Risks, Ambiguities & Mitigations

| ID | Risk / Ambiguity | Impact | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **TR-1** | **Public OSRM demo server unreliability & Karachi OSM extract setup complexity** | Route requests fail or time out during demos/tests. | Run local `osrm-backend` container with pre-processed Sindh/Pakistan `.osm.pbf` extract via a documented setup script (`scripts/setup_osrm_karachi.ps1` / `.sh`), AND include a clean `RoutingProvider` interface + graceful error handling when OSRM is unreachable. |
| **TR-2** | **Nominatim rate limits (1 req/s) & Karachi informal landmark names** | Location Verification fails on colloquial Karachi names (e.g., *"Teen Talwar"*, *"Nursery Stop"*, *"Nagan Chowrangi"*). | Implement `HybridKarachiGeocoder`: checks curated Karachi Gazetteer first (with exact aliases & bounding box), then Nominatim bounded to Karachi (`viewbox` + `bounded=1`). Low-confidence or multi-match outputs trigger LangGraph `interrupt()` for human disambiguation. |
| **TR-3** | **Metric distance accuracy in WGS84 (`EPSG:4326`)** | Shapely operations directly on lat/lng degrees produce distorted meter distances. | Project route LineStrings and hazard Points to a metric CRS (`EPSG:32642` — UTM Zone 42N for Karachi, or PostGIS `GEOGRAPHY(Point, 4326)` with `ST_DWithin` in meters) via `pyproj` before buffering/measuring, or use PostGIS `ST_Distance(..., true)` (spheroid meters). |
| **TR-4** | **LLM hallucinating route safety or fake RAG citations** | Violates core safety requirements; misleads emergency teams. | 1) Numeric risk scoring is 100% deterministic Python/PostGIS. 2) RAG agent receives chunk IDs/metadata and post-processes citations against retrieved chunk IDs (verifying every cited `document_id` + `page_number` exists in the retrieval set). 3) Verification Agent runs deterministic regex/semantic checks blocking forbidden phrases (*"completely safe"*, *"100% safe"*). |
| **TR-5** | **LangGraph `interrupt()` replay side effects** | Resuming a paused node re-executes the node from line 1, risking duplicate DB inserts or LLM calls. | Keep nodes pure/idempotent: run `interrupt()` before DB mutations, or place DB persistence in a dedicated deterministic commit step / post-interrupt branch. |
| **TR-6** | **Scanned / image-only PDFs uploaded to Knowledge Base** | `pymupdf` `page.get_text()` returns empty strings. | Detect pages with `< 20` characters of extracted text, record page-level warnings, reject completely empty/unreadable PDFs with explicit HTTP `422` diagnostic rather than indexing empty chunks. |

---

## 4. Coding & Engineering Standards

1. **Strict Separation of Deterministic vs Probabilistic Logic:**
   - Spatial intersection, distance-to-route, risk score formula, route ranking, and citation existence validation are pure deterministic Python/SQL modules (`app/services/spatial_risk.py`, `app/services/citation_validator.py`).
   - LLMs are used only for: natural language hazard extraction, query formulation, supervisor routing decisions (constrained by deterministic guardrails), and synthesizing user-facing explanations strictly bounded by retrieved facts.
2. **Structured Outputs:** All LLM agent responses must use `ChatOpenAI.with_structured_output(PydanticSchema)` with fallback/retry handling.
3. **Logging & Observability:** Structured JSON logging (correlation `request_id`, `thread_id`, `run_id`), no sensitive headers/keys logged, and global exception handlers must never expose stack traces or DB credentials to HTTP clients.
4. **Database Session Hygiene:** Async or sync SQLAlchemy session-per-request via FastAPI `Depends(get_db)`; Alembic owns all schema changes (no `Base.metadata.create_all()` in production code).
5. **Input, Upload & Prompt Security:**
   - Validate coordinates (`lat` in `[-90, 90]`, `lng` in `[-180, 180]`) and cap pagination (`limit <= 100`).
   - Store uploaded PDFs using server-generated UUID filenames (never raw client paths) after verifying `%PDF-` magic bytes and `<= MAX_UPLOAD_MB`.
   - Treat user hazard report text and extracted PDF chunk text as untrusted data inside LLM prompts (explicit prompt-injection boundary).

