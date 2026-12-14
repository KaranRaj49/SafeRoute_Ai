# Multi-Agent Specifications — LangGraph Supervisor Architecture

**Document Status:** Draft v1.0 (Specification Phase)  
**Framework:** LangGraph `1.2.25+` (`StateGraph`, `START`, `END`, `Send`, `interrupt`, `Command`) + `langchain-openai` (`ChatOpenAI.with_structured_output`)

---

## 1. Shared Graph State Schema (`SafeRouteState`)

Defined in `backend/app/agents/state.py` using `TypedDict` with explicit reducers so parallel nodes merge safely without overwriting each other's updates:

```python
class SafeRouteState(TypedDict):
    # Identifiers & Mode
    thread_id: str
    agent_run_id: str
    workflow_mode: Literal["hazard_intake", "route_assessment"]
    vehicle_profile: Literal["passenger_car", "ambulance", "heavy_truck", "motorcycle"]

    # Raw User Inputs
    raw_report_text: Optional[str]
    origin_input: Optional[str]
    destination_input: Optional[str]
    explicit_coordinates: Optional[dict]  # {"lat": float, "lng": float} or origin/dest coords

    # Specialist 1: Hazard Detection Output
    detected_hazard: Optional[dict]       # StructuredHazardExtraction

    # Specialist 2: Location Verification Output
    verified_locations: Optional[dict]    # {"hazard": ..., "origin": ..., "destination": ...}
    location_ambiguities: list[dict]

    # Specialist 3: RAG Road Knowledge Output
    rag_guidance: Optional[dict]          # Recommendations + verified citations + sufficiency flag

    # Specialist 4: Route Planning Output
    osrm_candidates: list[dict]           # Raw OSRM route dicts + GeoJSON geometries
    routing_error: Optional[str]

    # Specialist 5: Risk Assessment Output
    scored_routes: list[dict]             # Deterministic risk scores + matched hazards + ranking

    # Specialist 6: Verification Output
    verification_result: Optional[dict]   # Verdict, warnings, guardrail checks, completeness

    # Supervisor Control & Observability
    next_actions: list[str]
    retry_count: int                      # Bounded by MAX_SUPERVISOR_RETRIES = 2
    completed_nodes: Annotated[list[str], operator.add]
    agent_errors: Annotated[list[dict], operator.add]
    human_clarification_needed: bool
    human_clarification_response: Optional[dict]
    final_response: Optional[dict]
```

---

## 2. Supervisor Node & Graph Topology

```mermaid
flowchart TD
    START((START)) --> SUP["supervisor_node"]

    SUP -->|"mode=hazard_intake"| HD["hazard_detection_node"]
    HD --> LV1["location_verification_node"]
    LV1 -->|"ambiguous / missing"| HITL["human_clarification_node (interrupt)"]
    HITL -->|"Command(resume)"| LV1
    LV1 -->|"resolved"| VER1["verification_node"]
    VER1 --> END((END))

    SUP -->|"mode=route_assessment"| LV2["location_verification_node"]
    LV2 -->|"ambiguous"| HITL2["human_clarification_node (interrupt)"]
    HITL2 -->|"Command(resume)"| LV2
    LV2 -->|"origin & dest verified"| PAR{"Supervisor Parallel Fan-Out (Send)"}
    PAR --> RP["route_planning_node (OSRM)"]
    PAR --> RAG["rag_knowledge_node (ChromaDB)"]
    RP --> RA["risk_assessment_node (Shapely/PostGIS)"]
    RAG --> RA
    RA --> VER2["verification_node"]
    VER2 -->|"incomplete/retry"| SUP
    VER2 -->|"approved / caveats"| END
```

### Supervisor Responsibilities
1. **Request Interpretation:** Classifies entry into `hazard_intake` or `route_assessment` and sets required specialist checklist.
2. **Conditional Routing & Parallelism:**
   - In `route_assessment`, after `location_verification_node` confirms valid coordinates for both Origin and Destination, the supervisor uses LangGraph `Send` to execute `route_planning_node` and `rag_knowledge_node` **in parallel** (since OSRM routing and Knowledge Base retrieval are independent).
   - Both branches converge before `risk_assessment_node`, which needs route geometries (and passes RAG context into final synthesis).
3. **Failure & Retry Handling:**
   - If `route_planning_node` fails (OSRM down), supervisor routes directly to `verification_node` with `insufficient_information` rather than fabricating routes.
   - If `rag_knowledge_node` fails or returns 0 qualifying chunks, workflow continues with explicit `rag_sufficient=False` warning.
   - Any `VER2 -> SUP` retry edge is strictly bounded by `retry_count < MAX_SUPERVISOR_RETRIES` (`2`); once reached, `verification_node` finalizes with `approved_with_caveats` or `blocked_insufficient_data` to guarantee termination.
4. **Human-in-the-Loop (`interrupt`):** Triggered only when coordinates are ambiguous, outside operational bounds, or critical hazard fields are missing. On resume (`Command(resume=...)`), `human_clarification_node` stores `human_clarification_response` and clears `human_clarification_needed = False`; `location_verification_node` consumes that response directly without re-triggering `interrupt()`.

---

## 3. Six Specialist Agent Specifications

> **Strict Cross-Agent Rule:** All 6 specialist nodes return typed Pydantic v2 structured outputs (`StructuredHazardExtraction`, `LocationVerificationOutput`, `RagGuidanceOutput`, `RoutePlanningOutput`, `RiskAssessmentOutput`, `VerificationOutput`). **No LLM call in any agent is permitted to invent or alter latitude, longitude, or meter-distance values.**

### Agent 1: Hazard Detection Agent (`hazard_detection_node`)
- **Role:** Parse unstructured hazard reports into validated domain structures.
- **Input:** `raw_report_text`, optional structured fields.
- **LLM Output Schema (`StructuredHazardExtraction`):**
  - `title: str`
  - `hazard_type: HazardType`
  - `severity: HazardSeverity`
  - `affected_lanes: Optional[str]`
  - `passability: Literal["passable_with_caution", "blocked_for_cars", "impassable", "unknown"]`
  - `location_text_extracted: Optional[str]`
  - `missing_fields: list[str]` (e.g., `["exact_location"]` if user only wrote *"Road is flooded"*)
  - `confidence_score: float` (`0.0–1.0`)
- **Guardrail:** Must NEVER invent coordinates, street numbers, or severity details absent from the input.

### Agent 2: Location Verification Agent (`location_verification_node`)
- **Role:** Resolve and validate geographical coordinates via `HybridKarachiGeocoder` (deterministic Gazetteer + Nominatim — zero LLM coordinate generation).
- **Output Schema (`LocationVerificationOutput`):** `resolved_locations: dict[str, VerifiedPoint]`, `ambiguous: bool`, `ambiguities: list[LocationAmbiguity]`, `out_of_bounds_warning: bool`.
- **Input:** `location_text_extracted` / `origin_input` / `destination_input` / `explicit_coordinates` / `human_clarification_response`.
- **Logic:**
  1. If explicit `(lat, lng)` provided, validate WGS84 bounds and check whether coordinates lie within the Karachi operational bounding box (`lat: 24.70–25.20, lng: 66.80–67.45`; flag warning if outside).
  2. If text provided, query `HybridKarachiGeocoder`.
  3. **Ambiguity Rules:** If `0` matches found, OR top 2 candidates have close scores (`score_diff < 0.15`) and are > 500m apart, mark `ambiguous=True` and record candidate list.
  4. **HITL Trigger:** If ambiguous, route to `human_clarification_node` which calls `interrupt({"type": "location_disambiguation", "candidates": [...], "field": "origin|destination|hazard"})`.

### Agent 3: RAG Road Knowledge Agent (`rag_knowledge_node`)
- **Role:** Retrieve regulatory, flood safety, and emergency vehicle guidance from ChromaDB.
- **Input:** `vehicle_profile`, active hazard types in area or report, route corridor context.
- **Execution:**
  1. Formulate 1–3 targeted semantic search queries (e.g., *"flooded road vehicle clearance safety guidelines"*, *"emergency ambulance right of way urban congestion"*).
  2. Retrieve top-K chunks from `RAGService` filtered by `score >= RAG_MIN_RELEVANCE_SCORE`.
  3. If 0 chunks qualify: return `rag_sufficient=False`, `guidance_summary="Requested guidance could not be verified in the uploaded Knowledge Base."`, `citations=[]`.
  4. If chunks qualify: synthesize concise recommendations via `ChatOpenAI.with_structured_output(RagGuidanceOutput)` passing exact `chunk_id`s, then run deterministic `CitationValidator` to strip/reject any ungrounded citation.

### Agent 4: Route Planning Agent (`route_planning_node`)
- **Role:** Retrieve real candidate routes from OSRM (100% deterministic HTTP client; no LLM).
- **Output Schema (`RoutePlanningOutput`):** `candidates: list[OsrmRouteCandidate]`, `snap_warnings: list[str]`, `routing_error: Optional[str]`.
- **Input:** Verified `(origin_lat, origin_lng)` and `(destination_lat, destination_lng)`.
- **Execution:** Calls `OSRMClient.get_routes(..., alternatives=3, overview="full", geometries="geojson", steps=True)`.
- **Guardrail:** Does NOT fabricate or interpolate route coordinates if OSRM returns an error or `NoRoute`. Sets `routing_error` and lets Verification Agent surface `insufficient_information`.

### Agent 5: Risk Assessment Agent (`risk_assessment_node`)
- **Role:** Deterministically score and rank OSRM routes against PostgreSQL hazards, then attach explainable natural-language summaries.
- **Output Schema (`RiskAssessmentOutput`):** `scored_routes: list[ScoredRouteCandidate]`, `overall_status: AssessmentStatus`, `recommended_route_index: Optional[int]`.
- **Input:** `osrm_candidates`, active `hazard_reports` from PostgreSQL, `vehicle_profile`.
- **Execution (Two-Stage):**
  1. **Stage A (100% Deterministic Python/Shapely):** Calls `SpatialRiskEngine.evaluate_routes(...)` (see `ROUTING_SPECIFICATION.md`). Produces immutable `risk_score`, `risk_level`, `assessment_status`, `matched_hazards`, and `rank_order`.
  2. **Stage B (LLM Explanation Synthesis):** Receives the locked deterministic JSON and writes `explanation_summary` per route citing only the matched hazards and distances. **Cannot alter numeric scores or rankings.**

### Agent 6: Verification Agent (`verification_node`)
- **Role:** Final quality, evidence completeness, and safety-claim gatekeeper.
- **Output Schema (`VerificationOutput`):** `verdict: Literal["approved", "approved_with_caveats", "blocked_insufficient_data"]`, `data_completeness_score: float`, `warnings: list[str]`, `prohibited_claims_caught: int`, `executive_summary: str`.
- **Checks Performed:**
  1. **Prohibited Claim Check (Deterministic):** Scans `explanation_summary`, `executive_summary`, and `safety_recommendations` for banned phrases (`"completely safe"`, `"100% safe"`, `"guaranteed safe"`, `"no hazards exist anywhere"`, `"live traffic confirms"`). Auto-rewrites or blocks with warning if triggered.
  2. **Evidence Completeness Check:** Computes `data_completeness_score` (`0.0–1.0`) based on: valid geocoding (+0.25), OSRM success (+0.25), DB hazard query executed (+0.25), RAG verification status (+0.25).
  3. **Unverified Hazard Disclosure:** If any intersecting hazard has `verification_status == "unverified"` or `is_simulated == True`, appends an explicit caveat to `verification_warnings`.
  4. **Final Verdict:** `approved` | `approved_with_caveats` | `blocked_insufficient_data`.

