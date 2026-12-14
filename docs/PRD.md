# Product Requirements Document (PRD) — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)  
**Product Name:** SafeRoute AI  
**Tagline:** RAG-Powered Multi-Agent Road Hazard Detection and Intelligent Route Assessment System  
**Primary Demo Region:** Karachi, Pakistan (with realistic simulated incident data)

---

## 1. Executive Summary & Problem Statement

Drivers, fleet dispatchers, and emergency response teams in rapidly growing urban centers like Karachi face sudden, hyper-local road disruptions—urban monsoon flooding, traffic collisions, unannounced road closures, utility/BRT construction bottlenecks, severe potholes, and fallen trees. Standard routing engines (such as OSRM using static OpenStreetMap road graphs) cannot see newly reported incidents, nor can they combine spatial hazard proximity with official road safety and emergency response regulations.

**SafeRoute AI** solves this by uniting:
1. **Crowdsourced & Operator Road Hazard Reporting** with structured AI extraction and human-in-the-loop (HITL) verification.
2. **Deterministic Spatial Route Analysis** comparing OSRM candidate routes against stored PostgreSQL/PostGIS hazard geometries via Shapely/PostGIS.
3. **Evidence-Backed Road Safety Guidance (RAG)** grounded strictly in uploaded official manuals and regulations with document and page citations.
4. **Transparent Multi-Agent Orchestration** using a custom **LangGraph Supervisor** coordinating six specialist agents, visible to operators in an Operations Command Center.

---

## 2. Target Users & Personas

| Persona | Primary Needs | Key Workflows |
| :--- | :--- | :--- |
| **Emergency Response Dispatcher** (e.g., Rescue 1122 / Edhi / Ambulance Ops) | Rapidly assess safest viable routes to hospitals/incident sites while avoiding flooded or blocked corridors; access verified emergency driving protocols. | Route Analysis (`ambulance` profile), Interactive Map, Assessment Reports, Incident Management. |
| **Operations Center Analyst / Moderator** | Validate incoming hazard reports, resolve ambiguous locations, prevent false alarms from skewing routes, maintain the Road Safety Knowledge Base. | Incident Management (verify/reject/resolve), Agent Activity Center, RAG Knowledge Base Management. |
| **Commercial Fleet / Everyday Driver** | Report road hazards in plain language or by clicking on the map, compare candidate routes with clear hazard explanations and safety guidance. | Road Hazard Reporting, Route Analysis, Operations Dashboard. |

---

## 3. Core Functional Requirements (FR)

### FR-1: Road Hazard Reporting & Intake
- **FR-1.1:** Users can submit a hazard report via natural language description (e.g., *"Heavy waterlogging near Nursery Flyover on Shahrah-e-Faisal blocking two lanes"*), structured fields, and/or interactive map pin placement.
- **FR-1.2:** Supported hazard categories: `flooding`, `accident`, `road_blockage`, `construction`, `pothole_damage`, `fallen_tree`, `other`.
- **FR-1.3:** The Hazard Detection Agent extracts structured fields (`hazard_type`, `severity`, `affected_lanes`, `passability`, `missing_fields`) without fabricating unstated facts.
- **FR-1.4:** The Location Verification Agent resolves text landmarks/addresses to `(latitude, longitude)` and detects ambiguity (e.g., multiple matches or low confidence), triggering an interactive confirmation prompt before persisting or routing against unverified coordinates.
- **FR-1.5:** All seeded demo incidents are explicitly flagged `is_simulated = true` and visibly badged in the UI and API responses.

### FR-2: Interactive Hazard Map & Incident Management
- **FR-2.1:** Display an interactive OpenStreetMap-backed map (React Leaflet) centered on Karachi (`24.8607, 67.0011`) by default.
- **FR-2.2:** Render hazard markers color-coded by severity (`low`, `medium`, `high`, `critical`) and visually distinguish `verified`, `unverified`, `resolved`, and `simulated` incidents.
- **FR-2.3:** Allow filtering by hazard type, severity, verification status, time window, and simulated-data toggle.
- **FR-2.4:** Provide human operator controls to `verify`, `reject`, `resolve`, or `reopen` incidents, recording an immutable verification audit event.

### FR-3: Hazard-Aware Route Assessment
- **FR-3.1:** Users enter or map-pick an Origin and Destination, select a vehicle/travel profile (`passenger_car`, `ambulance`, `heavy_truck`, `motorcycle`), and request route analysis.
- **FR-3.2:** System queries OSRM for primary and alternative candidate routes (`alternatives=true`, GeoJSON geometry, distance, duration).
- **FR-3.3:** System deterministically compares each candidate route geometry against active hazards in PostgreSQL using Shapely / PostGIS spatial buffering and distance calculations.
- **FR-3.4:** System computes a transparent, explainable `risk_score` (`0–100`) and assigns one of the strictly controlled assessment statuses:
  - `reported_hazard_detected`
  - `no_reported_hazards_found`
  - `insufficient_information`
  - `requires_human_verification`
- **FR-3.5:** System ranks candidate routes and lists every intersecting/nearby hazard with exact distance-to-route (meters), severity, verification status, and recency.
- **FR-3.6:** **Safety Claim Guardrail:** The system MUST NEVER claim a route is "completely safe", "100% safe", or imply live traffic/road-closure awareness beyond reported database records.

### FR-4: RAG Road Safety Knowledge Base
- **FR-4.1:** Operators can upload PDF documents categorized under:
  - `road_safety_guidelines`
  - `traffic_regulations`
  - `flood_safety_guidelines`
  - `emergency_response_procedures`
  - `road_infrastructure_docs`
  - `emergency_vehicle_guidelines`
- **FR-4.2:** System extracts text per page (PyMuPDF), cleans artifacts, chunks text with page metadata, generates OpenAI embeddings, and stores vectors in ChromaDB.
- **FR-4.3:** During route assessment or direct KB search, the RAG Road Knowledge Agent retrieves relevant chunks and generates guidance strictly citing real `document_title`, `filename`, `page_number`, and `chunk_id`.
- **FR-4.4:** If no relevant document meets the similarity threshold, the agent MUST explicitly state that the requested guidance could not be verified from the Knowledge Base.

### FR-5: Multi-Agent Supervisor Visibility (Agent Activity Center)
- **FR-5.1:** Users can inspect how the LangGraph Supervisor coordinates the six specialists for any hazard intake or route assessment run.
- **FR-5.2:** Display step-by-step execution traces: node name, execution order, parallel vs sequential branches, duration, structured output summary, errors/retries, and HITL interrupts.

### FR-6: Route Assessment Reports & Operations Dashboard
- **FR-6.1:** Operations Dashboard summarizes active hazards, severity distribution, recent route assessments, verification queue count, and subsystem health (`PostgreSQL`, `OSRM`, `ChromaDB`, `OpenAI`).
- **FR-6.2:** Route Assessment Reports present a consolidated, exportable (JSON / Markdown) decision dossier combining route rankings, spatial evidence, RAG citations, and Verification Agent warnings.

---

## 4. Non-Functional Requirements (NFR)

- **NFR-1 (Transparency & Auditability):** Deterministic spatial calculations must be 100% reproducible given the same route geometry and hazard snapshot; LLM agents cannot override deterministic numeric risk scores.
- **NFR-2 (Human-in-the-Loop Safety):** Ambiguous locations and critical unverified hazard impacts must support pausing execution (`interrupt`) for human confirmation.
- **NFR-3 (Performance):** Map hazard queries < 300ms; OSRM + deterministic spatial scoring < 1.5s; full multi-agent route assessment < 15s under normal OpenAI API latency.
- **NFR-4 (Security & Privacy):** Zero hardcoded API keys; all secrets loaded via environment variables; strict Pydantic input validation; PDF upload size/MIME validation.
- **NFR-5 (Modularity & Extensibility):** Geocoding, routing (OSRM), vector store (ChromaDB), and LLM models abstracted behind clean service interfaces.

---

## 5. MVP Scope vs Post-MVP Scope

### In Scope (MVP — Karachi Demonstration)
1. Full-stack React + FastAPI + PostgreSQL/PostGIS + ChromaDB + OSRM Docker Compose environment.
2. Karachi realistic simulated incident dataset (`is_simulated=true`, 12–15 diverse incidents across major Karachi corridors).
3. Karachi gazetteer fallback + OpenStreetMap Nominatim geocoding abstraction.
4. Custom LangGraph `StateGraph` Supervisor + 6 Specialist Nodes + HITL `interrupt()`/`Command(resume=...)` flow.
5. Deterministic Shapely/PostGIS hazard-to-route intersection & transparent scoring engine.
6. PDF upload, chunking, embedding, ChromaDB retrieval, and strict page-level citations.
7. All 8 Command Center UI modules in a cohesive dark-slate/high-contrast operations layout.
8. Automated unit, integration, and component test suites (`pytest`, `httpx`, `vitest`, `@testing-library/react`).

### Out of Scope for MVP (Future Roadmap)
- Live streaming traffic/GPS telemetry ingestion (e.g., Waze/Google Traffic/IoT sensors).
- Multi-tenant organization RBAC and OAuth2 SSO authentication (MVP uses single-operator/demo role header or open local workspace with audit attribution).
- Real-time WebSocket push across multiple concurrent browser clients (MVP uses TanStack Query polling + SSE/polling for agent runs).
- Mobile native apps (iOS/Android) or offline tile caching.
- Automated computer-vision hazard detection from dashcam video/images.

---

## 6. Success & Acceptance Criteria (High-Level)

1. An operator can upload a flood safety PDF, verify chunks/pages are indexed, and receive exact `(filename, page_number)` citations when analyzing a route passing near a flooded Karachi road.
2. Submitting a vague hazard report (e.g., *"Flooding on Main Road"*) triggers Location Verification ambiguity detection and pauses for human clarification rather than silently placing a bad pin.
3. Requesting routes between two Karachi points returns up to 3 OSRM candidate routes; if Route 1 intersects a verified critical flooding hazard and Route 2 avoids it, Route 2 is ranked above Route 1 with transparent meter-distance evidence, and Route 2 is labeled `No reported hazards found in available data` (never *"100% safe"*).
4. The Verification Agent blocks or flags any response containing unsupported safety claims or missing evidence.
5. Every module passes automated tests with deterministic spatial and RAG citation assertions.

