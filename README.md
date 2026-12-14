# SafeRoute AI

SafeRoute AI is a Python backend for collecting road hazard reports and assessing candidate routes against recorded incidents. It combines FastAPI, a PostgreSQL/PostGIS operational database, a persistent ChromaDB knowledge base, OSRM routing, deterministic spatial risk scoring, and a LangGraph workflow with six specialist agents.

The service reports hazards found in its available records. It does not provide live traffic or closure monitoring, and a route with no matching records is not a safety guarantee. Demonstration incidents must be marked `is_simulated: true`.

## Technology

- Python 3.11 or newer; FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- PostgreSQL with PostGIS for operational data
- LangGraph and LangChain for workflow orchestration and model integrations
- ChromaDB with OpenAI embeddings for persistent document retrieval
- PyMuPDF for PDF extraction
- OSRM and a Karachi gazetteer/Nominatim for routing and geocoding
- Shapely and pyproj for deterministic route-to-hazard distance and risk calculations
- pytest, Ruff, and mypy for backend verification

## Setup

From the repository root, create a backend environment and install the project:

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Alternatively, use `uv sync --extra dev` if `uv` is installed.

Create a private environment file in `backend/` and edit its values:

```powershell
Copy-Item ..\.env.example .env
```

The settings loader reads `.env` relative to the process working directory. Keep real API keys and database credentials out of source control. The sample values in `.env.example` are placeholders and must be replaced for real integrations.

## Database

Run PostgreSQL with PostGIS enabled, create the configured database, and set `DATABASE_URL` in `backend/.env`. The migration creates the PostGIS extension (the database user needs permission) and application tables:

```powershell
cd backend
alembic upgrade head
```

The schema migration is also exercised against SQLite in automated tests. SQLite tests do not verify PostgreSQL/PostGIS connectivity, production permissions, or spatial SQL behavior.

## RAG knowledge base

Set `OPENAI_API_KEY`, `OPENAI_EMBEDDING_MODEL`, `CHROMA_PERSIST_DIR`, and `UPLOAD_DIR`. ChromaDB runs embedded in the backend and persists at `CHROMA_PERSIST_DIR`; uploaded PDFs are stored under `UPLOAD_DIR`. The upload API validates PDF content and size, extracts page text with PyMuPDF, chunks each page, creates embeddings, and stores citation metadata in PostgreSQL and ChromaDB.

Uploading and semantic search require a working OpenAI embeddings API key. Automated tests use generated PDFs, a real temporary ChromaDB store, and deterministic local test embeddings, so they verify persistence and citations without external API calls.

## LangGraph workflow

The graph coordinates hazard detection, location verification, RAG knowledge, route planning, risk assessment, and verification. Route planning and RAG retrieval run as parallel branches after endpoint verification. Hazard distance, risk scores, route ranking, and citation validation are deterministic. Ambiguous locations can pause for human clarification and resume in the same process.

The API currently uses an in-memory LangGraph checkpointer. Pending human clarification does not survive a backend restart and is not shared across multiple workers. PostgreSQL checkpoint storage is not configured yet.

## API

Start the backend from `backend/` after configuring its environment and database:

```powershell
uvicorn app.main:app --reload
```

Interactive OpenAPI documentation is available at `http://localhost:8000/docs`. Versioned endpoints use `/api/v1`; Module 07 also retains short compatibility paths. Main workflows include:

- `POST /api/incidents`, `GET /api/incidents`, `GET /api/incidents/{hazard_id}`
- `POST /api/routes/analyze`, `GET /api/routes/{assessment_id}`
- `POST /api/documents/upload`, `GET /api/documents`, `POST /api/knowledge/search`
- `GET /api/agents/{run_id}`, `GET /api/health`

Incident intake and route analysis have resume endpoints for human clarification. See [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) for request and response schemas. The backend does not currently implement authentication or authorization; do not expose it to untrusted networks.

For real route analysis, configure an OSRM service and set `OSRM_BASE_URL`. The service uses a local Karachi gazetteer first and Nominatim as a fallback. Nipa Chowrangi is not currently in the local gazetteer, so geocoding that landmark depends on Nominatim or human-supplied coordinates. OSRM and Nominatim availability and coverage can vary.

The current health endpoint actively checks the database connection, but its OSRM and ChromaDB fields indicate configuration rather than a live service probe. OpenAI health likewise reports whether a key is configured, not whether a model request succeeds.

## Testing and quality checks

From `backend/`:

```powershell
python -m pytest -q
ruff check .
mypy app
```

The suite uses SQLite, mocked OSRM/geocoding providers, generated PDFs, and temporary ChromaDB persistence. It does not call the live OpenAI API, public Nominatim, or an actual OSRM server. A successful automated run therefore does not establish that those services or a configured PostgreSQL server are reachable.

On Windows environments where pytest cannot create its default temp directory, use a workspace-local base directory:

```powershell
python -m pytest -q --basetemp=.pytest-tmp -p no:cacheprovider
```

