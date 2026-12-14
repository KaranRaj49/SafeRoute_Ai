# Architecture Decision Records (ADRs) — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)

---

## ADR-001: Custom LangGraph `StateGraph` Supervisor vs Prebuilt Black-Box Supervisor
- **Context:** We need one Supervisor coordinating six specialized responsibilities with parallel execution, deterministic spatial steps, structured outputs, and human-in-the-loop interrupts.
- **Decision:** Build an explicit custom `StateGraph(SafeRouteState)` with a dedicated `supervisor_node`, deterministic conditional routing edges, `Send` fan-out for parallel branches, and native LangGraph `interrupt()` / `Command(resume=...)`.
- **Consequences:** Full visibility into every state transition for the Agent Activity Center; avoids hidden prompt loops; enforces strict boundaries so deterministic spatial math cannot be bypassed by an LLM.

## ADR-002: Deterministic Spatial Risk Engine Separate from OSRM and LLMs
- **Context:** OSRM computes shortest/fastest paths on static OSM graphs and has no awareness of SafeRoute AI's reported hazards. LLMs cannot accurately measure geometric distances between a LineString and Point coordinates.
- **Decision:** Use OSRM strictly to obtain candidate `LineString` geometries, distances, and base durations. Compute hazard intersections, meter-level distances (via `pyproj` UTM Zone 42N projection + Shapely `2.2.0` / PostGIS spheroid functions), and numerical risk scores deterministically in Python/PostGIS.
- **Consequences:** 100% reproducible, auditable risk scores and exact meter distances; LLMs only summarize and contextualize the deterministic findings.

## ADR-003: PostgreSQL + PostGIS as Primary Operational Database (SQLite Only for Isolated Unit Tests)
- **Context:** Hazard locations, spatial proximity queries, audit logs, and LangGraph checkpoint state need transactional durability and spatial indexing.
- **Decision:** Use PostgreSQL 16 + PostGIS 3.4 (`GeoAlchemy2`) in Docker Compose and production; allow SQLite only in isolated unit tests with a clean spatial service abstraction (`Haversine` / `Shapely` in-memory fallback when running pure unit tests without Postgres).
- **Consequences:** Spatial queries (`ST_DWithin`, GiST index) scale cleanly while unit tests remain fast and runnable without a running Postgres container.

## ADR-004: Hybrid Karachi Gazetteer + Nominatim Geocoding Abstraction
- **Context:** Public Nominatim enforces a strict 1 req/sec rate limit and often misses local Karachi colloquialisms (e.g., *"Teen Talwar"*, *"Nursery"*, *"Korangi Crossing"*).
- **Decision:** Implement an abstract `GeocodingProvider` with `HybridKarachiGeocoder` checking an exact/fuzzy local Karachi landmark gazetteer first before falling back to bounded Nominatim queries. Ambiguous or low-confidence results trigger human clarification via LangGraph `interrupt()`.
- **Consequences:** Fast, reliable demo experience in Karachi while remaining genuinely extensible to any city or commercial geocoder (Google/Mapbox) by swapping the provider.

## ADR-005: Strict Citation Verification for RAG Road Knowledge Agent
- **Context:** Generative models sometimes invent plausible document titles or page numbers when retrieved context is weak.
- **Decision:** Store explicit `document_id`, `filename`, `page_number`, and `chunk_id` in ChromaDB chunk metadata. After LLM generation, a deterministic `CitationValidator` verifies every cited source against the actual retrieved chunk IDs and enforces a similarity score threshold (`RAG_MIN_RELEVANCE_SCORE`). If no chunks qualify, the system skips speculative advice and returns *"Requested guidance could not be verified in the uploaded Knowledge Base."*
- **Consequences:** Eliminates fabricated regulatory citations.

## ADR-006: Modern PyMuPDF (`import pymupdf`) and `langchain_chroma` Partner Package
- **Context:** Legacy `fitz` imports and `langchain.vectorstores.Chroma` are deprecated/removed in modern 2025/2026 releases.
- **Decision:** Standardize on `import pymupdf` (PyMuPDF `2.x`) and `from langchain_chroma import Chroma` (`langchain-chroma >= 1.2.0`).
- **Consequences:** Clean compatibility with Python 3.12 and latest LangChain `1.5+` ecosystem.

## ADR-007: Prohibited "Completely Safe" Claims & Mandatory Status Taxonomy
- **Context:** Advising drivers or ambulances that a route is "safe" creates liability and misrepresents crowdsourced/unverified data.
- **Decision:** Enforce an explicit 4-value status enum (`reported_hazard_detected`, `no_reported_hazards_found`, `insufficient_information`, `requires_human_verification`) across DB schemas, API responses, Verification Agent rules, and UI labels.
- **Consequences:** Clear, honest operational semantics aligned with safety-critical command centers.

