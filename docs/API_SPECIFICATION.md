# API Specification — SafeRoute AI (`/api/v1`)

**Document Status:** Draft v1.0 (Specification Phase)  
**Protocol:** HTTP/JSON + Multipart Form Data (PDF upload)  
**Interactive Docs:** FastAPI OpenAPI (`/docs`, `/openapi.json`)

---

## 1. Standard Conventions & Error Envelope

All endpoints are prefixed with `/api/v1`.  
All error responses follow a consistent JSON envelope:

```json
{
  "error": {
    "code": "EXTERNAL_SERVICE_UNAVAILABLE",
    "message": "OSRM routing service timed out after 10.0s.",
    "details": { "service": "osrm", "retryable": true },
    "request_id": "9f8c2a1b-..."
  }
}
```

### 1.1 Compatibility API Paths

Module 07 exposes the requested short `/api/*` paths as aliases to the same services and schemas used by the versioned `/api/v1/*` contract. Existing knowledge routes remain available at `/api/documents/upload`, `/api/documents`, and `/api/knowledge/search`.

| Method | Short path | Versioned path | Request / response |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | `/api/v1/health` | `HealthResponse` |
| `POST` | `/api/incidents` | `/api/v1/hazards/intake` | `HazardIntakeRequest` -> `HazardIntakeResponse`; `201` persisted, `202` clarification required |
| `GET` | `/api/incidents` | `/api/v1/hazards` | `PaginatedHazardResponse` |
| `GET` | `/api/incidents/{hazard_id}` | `/api/v1/hazards/{hazard_id}` | `HazardDetailResponse`, including audit history |
| `POST` | `/api/routes/analyze` | `/api/v1/routes/assess` | `RouteAssessRequest` -> `RouteAssessmentResponse`; `202` while waiting for clarification |
| `GET` | `/api/routes/{assessment_id}` | `/api/v1/routes/assessments/{assessment_id}` | Saved `RouteAssessmentResponse` |
| `POST` | `/api/documents/upload` | `/api/v1/knowledge/documents` | Multipart `file`, `title`, `category` -> `KnowledgeDocumentResponse` |
| `GET` | `/api/documents` | `/api/v1/knowledge/documents` | `list[KnowledgeDocumentResponse]` |
| `POST` | `/api/knowledge/search` | `/api/v1/knowledge/search` | `KnowledgeSearchRequest` -> `KnowledgeSearchResponse` |
| `GET` | `/api/agents/{run_id}` | `/api/v1/agents/runs/{run_id}` | `AgentRunDetailResponse` |

Incident and route workflows also expose `POST /api/incidents/{thread_id}/resume` and `POST /api/routes/analyze/{thread_id}/resume` (plus the corresponding `/api/v1` resume paths) to complete LangGraph human clarification. Agent run records are committed before execution, transition through `running`, `waiting_human`, `completed`, or `failed`, and include persisted specialist trace summaries. Route candidates and the final report are committed with the associated assessment request. The current API runtime shares an in-memory LangGraph checkpointer across requests in one process; a process restart or multi-worker deployment needs PostgreSQL-backed checkpointing before HITL resume is durable across workers/restarts.

---

## 2. Endpoints by Domain

### 2.1 Health & Dashboard
| Method | Path | Description | Response (`200`) |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Subsystem health probe (PostgreSQL/PostGIS, ChromaDB, OSRM, OpenAI key configured). | `HealthResponse` |
| `GET` | `/api/v1/dashboard/summary` | Operations Dashboard KPIs: active hazards by type/severity, pending verifications, recent assessments, KB doc count. | `DashboardSummaryResponse` |

### 2.2 Hazard Reports & Incident Management (`/api/v1/hazards`)
| Method | Path | Description | Request / Query | Response |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/hazards` | List/filter hazards for map & table. | `?hazard_type=&severity=&verification_status=&lifecycle_status=active&include_simulated=true&limit=100&offset=0` | `PaginatedHazardResponse` |
| `GET` | `/api/v1/hazards/{hazard_id}` | Get single hazard + verification audit history. | Path `UUID` | `HazardDetailResponse` |
| `POST` | `/api/v1/hazards/intake` | Submit natural-language or structured hazard report through LangGraph Supervisor (`hazard_intake`). | `HazardIntakeRequest` | `HazardIntakeResponse` (`201` if persisted or `202` if `waiting_human`) |
| `POST` | `/api/v1/hazards/intake/{thread_id}/resume` | Resume a paused hazard intake workflow with human clarification (`Command(resume=...)`). | `HumanClarificationResumeRequest` | `HazardIntakeResponse` |
| `PATCH` | `/api/v1/hazards/{hazard_id}/verify` | Human operator action: `verify`, `reject`, `resolve`, `reopen`. | `HazardVerificationActionRequest` | `HazardDetailResponse` |
| `DELETE` | `/api/v1/hazards/{hazard_id}` | Soft-expire hazard (`lifecycle_status = 'expired'`) while preserving `hazard_verification_events` audit history. | Path `UUID` | `204 No Content` |

**`HazardIntakeRequest` Example:**
```json
{
  "description": "Severe monsoon flooding near Nursery Flyover blocking eastbound lanes",
  "title": "Nursery Flyover Waterlogging",
  "hazard_type": "flooding",
  "severity": "high",
  "location_text": "Nursery Flyover, Shahrah-e-Faisal, Karachi",
  "area_name": "Shahrah-e-Faisal",
  "affected_lanes": "2 eastbound lanes",
  "passability": "blocked_for_cars",
  "latitude": null,
  "longitude": null,
  "reporter_type": "driver",
  "is_simulated": false
}
```

**`HazardVerificationActionRequest`:**
```json
{
  "action": "verify",
  "actor": "ops_analyst_01",
  "rationale": "Confirmed via traffic control camera and municipal alert."
}
```
(`action` enum: `verify` | `reject` | `resolve` | `reopen`)

**`HumanClarificationResumeRequest`:**
```json
{
  "selected_candidate": { "label": "Nursery Flyover, Shahrah-e-Faisal", "lat": 24.8648, "lng": 67.0604 },
  "custom_lat": null,
  "custom_lng": null,
  "clarification_text": null
}
```

**`HazardIntakeResponse` (Paused for HITL `202 Accepted`):**
```json
{
  "status": "waiting_human",
  "thread_id": "hr_84f1e2...",
  "agent_run_id": "3c1b...",
  "interrupt": {
    "type": "location_disambiguation",
    "prompt": "Multiple matching locations found. Please confirm coordinates.",
    "candidates": [
      { "label": "Nursery Flyover, Shahrah-e-Faisal", "lat": 24.8648, "lng": 67.0604, "confidence": 0.91 },
      { "label": "Nursery Bus Stop, PECHS Block 6", "lat": 24.8659, "lng": 67.0581, "confidence": 0.86 }
    ]
  },
  "hazard": null
}
```

### 2.3 Route Analysis & Assessment Reports (`/api/v1/routes`)
| Method | Path | Description | Request | Response |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/routes/assess` | Trigger LangGraph Supervisor (`route_assessment`) for Origin -> Destination. | `RouteAssessRequest` | `RouteAssessmentResponse` (`200` completed or `202` `waiting_human`) |
| `POST` | `/api/v1/routes/assess/{thread_id}/resume` | Resume paused route assessment after location disambiguation. | `HumanClarificationResumeRequest` | `RouteAssessmentResponse` |
| `GET` | `/api/v1/routes/assessments` | List historical route assessment reports. | `?limit=20&offset=0` | `PaginatedAssessmentList` |
| `GET` | `/api/v1/routes/assessments/{assessment_id}` | Full Route Assessment Report dossier (candidates, GeoJSON, matched hazards, RAG citations, verification verdict). | Path `UUID` | `RouteAssessmentResponse` |
| `GET` | `/api/v1/routes/assessments/{assessment_id}/export` | Export assessment report as downloadable JSON or Markdown (`?format=json|markdown`). | Query `format` | File stream / JSON |

**`RouteAssessRequest`:**
```json
{
  "origin_text": "Saddar Empress Market, Karachi",
  "origin_lat": null,
  "origin_lng": null,
  "destination_text": "Jinnah Postgraduate Medical Centre (JPMC)",
  "destination_lat": null,
  "destination_lng": null,
  "vehicle_profile": "ambulance"
}
```

**`RouteAssessmentResponse` (Paused for HITL `202 Accepted`):**
```json
{
  "assessment_id": "a7b2...",
  "agent_run_id": "91d4...",
  "thread_id": "rt_55c1...",
  "status": "waiting_human",
  "interrupt": {
    "type": "location_disambiguation",
    "field": "origin",
    "prompt": "Multiple matching locations found for 'Nursery'. Please select one.",
    "candidates": [
      { "label": "Nursery Flyover, Shahrah-e-Faisal", "lat": 24.8648, "lng": 67.0604, "confidence": 0.91 }
    ]
  },
  "candidates": [],
  "report": null
}
```

**`RouteAssessmentResponse` (Completed `200 OK`):**
```json
{
  "assessment_id": "a7b2...",
  "agent_run_id": "91d4...",
  "thread_id": "rt_55c1...",
  "status": "completed",
  "origin": { "label": "Empress Market, Saddar", "lat": 24.8622, "lng": 67.0282 },
  "destination": { "label": "JPMC, Rafiqui Shaheed Road", "lat": 24.8524, "lng": 67.0439 },
  "vehicle_profile": "ambulance",
  "overall_status": "reported_hazard_detected",
  "candidates": [
    {
      "id": "rc_1...",
      "rank_order": 1,
      "route_index": 1,
      "distance_meters": 3420.5,
      "duration_seconds": 410.0,
      "risk_score": 0.0,
      "risk_level": "low",
      "assessment_status": "no_reported_hazards_found",
      "geometry_geojson": { "type": "LineString", "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]] },
      "matched_hazards": [],
      "explanation_summary": "No reported hazards found along this 3.42 km corridor in available SafeRoute AI records."
    }
  ],
  "report": {
    "recommended_route_id": "rc_1...",
    "executive_summary": "Candidate Route #2 is ranked #1 with no reported hazards found in available data...",
    "safety_recommendations": [
      "Follow emergency right-of-way and reduced speed guidelines when approaching wet intersections."
    ],
    "rag_citations": [
      {
        "document_id": "doc_1...",
        "document_title": "Emergency Vehicle Urban Response Manual",
        "filename": "emergency_vehicle_sop.pdf",
        "page_number": 7,
        "chunk_id": "doc_1_p7_c1",
        "relevance_score": 0.84,
        "quote": "Emergency response vehicles approaching standing water..."
      }
    ],
    "verification_verdict": "approved_with_caveats",
    "verification_warnings": [
      "Dataset includes simulated Karachi demonstration hazards.",
      "Live traffic conditions and unreported road closures are not monitored."
    ],
    "data_completeness_score": 1.0
  }
}
```

### 2.4 RAG Knowledge Base (`/api/v1/knowledge`)
| Method | Path | Description | Request | Response |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/knowledge/documents` | Upload & index a PDF (`multipart/form-data`: `file`, `title`, `category`). | Multipart | `201 Created` (`KnowledgeDocumentResponse`) |
| `GET` | `/api/v1/knowledge/documents` | List indexed PDFs (`?category=&status=`). | Query | `list[KnowledgeDocumentResponse]` |
| `GET` | `/api/v1/knowledge/documents/{doc_id}/chunks` | Inspect extracted chunks and page numbers. | `?limit=50&offset=0` | `PaginatedChunkResponse` |
| `DELETE` | `/api/v1/knowledge/documents/{doc_id}` | Delete PDF from disk, PostgreSQL, and ChromaDB. | Path `UUID` | `204 No Content` |
| `POST` | `/api/v1/knowledge/search` | Direct semantic query + verified citation test console. | `KnowledgeSearchRequest` | `KnowledgeSearchResponse` |

### 2.5 Agent Activity Center (`/api/v1/agents`)
| Method | Path | Description | Response |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/agents/runs` | List recent LangGraph runs (`?workflow_mode=&status=&limit=25`). | `list[AgentRunSummary]` |
| `GET` | `/api/v1/agents/runs/{run_id}` | Full execution trace with ordered `agent_step_logs` (inputs, outputs, durations, parallel groups). | `AgentRunDetailResponse` |
| `GET` | `/api/v1/agents/karachi-gazetteer` | List known Karachi landmark presets for quick UI autocomplete/testing. | `list[GazetteerEntry]` |

