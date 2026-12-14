# Database Schema Specification — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)  
**Engine:** PostgreSQL 16 + PostGIS 3.4 (Primary) | SQLite (Isolated Unit Tests Only)

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    hazard_reports ||--o{ hazard_verification_events : "has audit trail"
    route_assessment_requests ||--o{ route_candidates : "evaluates"
    route_assessment_requests ||--o| route_assessment_reports : "produces"
    route_assessment_reports }o--o| route_candidates : "recommends"
    agent_runs ||--o{ agent_step_logs : "records steps"
    route_assessment_requests ||--o| agent_runs : "executed by"
    hazard_reports ||--o| agent_runs : "ingested by"
    knowledge_documents ||--o{ knowledge_chunks : "contains"
```

---

## 2. Table Definitions

### 2.1 `hazard_reports`
Stores all user-submitted and seeded simulated road hazards.

| Column | Type | Constraints / Default | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK`, default `uuid4` | Primary identifier. |
| `title` | `VARCHAR(200)` | `NOT NULL` | Concise summary (e.g., *"Waterlogging near Nursery Flyover"*). |
| `description` | `TEXT` | `NOT NULL` | Original report text or detailed incident note. |
| `hazard_type` | `VARCHAR(40)` | `NOT NULL`, `INDEX` | Enum: `flooding`, `accident`, `road_blockage`, `construction`, `pothole_damage`, `fallen_tree`, `other`. |
| `severity` | `VARCHAR(20)` | `NOT NULL`, `INDEX` | Enum: `low`, `medium`, `high`, `critical`. |
| `verification_status` | `VARCHAR(30)` | `NOT NULL`, default `'unverified'`, `INDEX` | Enum: `unverified`, `verified`, `rejected`, `needs_clarification`. |
| `lifecycle_status` | `VARCHAR(20)` | `NOT NULL`, default `'active'`, `INDEX` | Enum: `active`, `resolved`, `expired`. |
| `latitude` | `DOUBLE PRECISION` | `NOT NULL` | WGS84 latitude. |
| `longitude` | `DOUBLE PRECISION` | `NOT NULL` | WGS84 longitude. |
| `geom` | `GEOGRAPHY(POINT, 4326)` | `NOT NULL`, `GIST INDEX` | PostGIS point for meter-accurate `ST_DWithin` / `ST_Distance`. |
| `address_text` | `VARCHAR(300)` | `NULLABLE` | Resolved street/landmark string. |
| `area_name` | `VARCHAR(120)` | `NULLABLE`, `INDEX` | Karachi town/corridor (e.g., *"Shahrah-e-Faisal"*, *"Clifton"*). |
| `affected_lanes` | `VARCHAR(80)` | `NULLABLE` | Extracted structured detail (e.g., *"2 eastbound lanes"*). |
| `passability` | `VARCHAR(40)` | `NULLABLE` | `passable_with_caution` \| `blocked_for_cars` \| `impassable` \| `unknown`. |
| `reporter_type` | `VARCHAR(30)` | `NOT NULL`, default `'driver'` | `driver` \| `emergency_team` \| `operator` \| `system_seed`. |
| `is_simulated` | `BOOLEAN` | `NOT NULL`, default `false`, `INDEX` | **Mandatory flag** distinguishing Karachi demo seed data from live reports. |
| `confidence_score` | `DOUBLE PRECISION` | `NOT NULL`, default `0.5` | Extraction/location confidence (`0.0–1.0`). |
| `missing_fields_json` | `JSONB` | `NOT NULL`, default `'[]'` | Fields identified as missing by Hazard Detection Agent. |
| `agent_run_id` | `UUID` | `FK -> agent_runs.id`, `NULLABLE` | Traceability back to intake workflow. |
| `reported_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Incident timestamp used for recency decay. |
| `expires_at` | `TIMESTAMPTZ` | `NULLABLE` | Optional auto-expiry hint. |
| `verified_by` | `VARCHAR(100)` | `NULLABLE` | Operator name/ID who verified or rejected. |
| `verified_at` | `TIMESTAMPTZ` | `NULLABLE` | Verification timestamp. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Audit creation time. |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Audit update time. |

### 2.2 `hazard_verification_events`
Immutable audit log for human approval decisions on hazards.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | |
| `hazard_id` | `UUID` | `FK -> hazard_reports.id ON DELETE CASCADE`, `INDEX` | |
| `previous_status` | `VARCHAR(30)` | `NOT NULL` | |
| `new_status` | `VARCHAR(30)` | `NOT NULL` | |
| `actor` | `VARCHAR(100)` | `NOT NULL` | Operator identifier. |
| `rationale` | `TEXT` | `NULLABLE` | Human decision note. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

### 2.3 `knowledge_documents`
Metadata registry for uploaded PDF safety manuals & regulations.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | |
| `title` | `VARCHAR(255)` | `NOT NULL` | Display title. |
| `filename` | `VARCHAR(255)` | `NOT NULL` | Original sanitized filename. |
| `file_path` | `VARCHAR(500)` | `NOT NULL` | Path under `UPLOAD_DIR`. |
| `sha256_hash` | `CHAR(64)` | `UNIQUE`, `NOT NULL` | Prevents duplicate indexing of identical files. |
| `category` | `VARCHAR(60)` | `NOT NULL`, `INDEX` | Enum `KnowledgeCategory`. |
| `page_count` | `INTEGER` | `NOT NULL`, default `0` | Total pages extracted by PyMuPDF. |
| `chunk_count` | `INTEGER` | `NOT NULL`, default `0` | Chunks stored in ChromaDB. |
| `ingestion_status` | `VARCHAR(30)` | `NOT NULL`, default `'processing'` | `processing` \| `indexed` \| `failed`. |
| `error_message` | `TEXT` | `NULLABLE` | Diagnostic on extraction/embedding error. |
| `is_simulated_sample` | `BOOLEAN` | `NOT NULL`, default `false` | Marks demo sample PDFs if seeded. |
| `uploaded_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

### 2.4 `knowledge_chunks`
SQL mirror of chunk identifiers & page references stored in ChromaDB (enables fast UI inspection and deterministic citation verification without scanning Chroma).

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | |
| `document_id` | `UUID` | `FK -> knowledge_documents.id ON DELETE CASCADE`, `INDEX` | |
| `chroma_id` | `VARCHAR(120)` | `UNIQUE`, `NOT NULL` | Exact ID in ChromaDB collection. |
| `page_number` | `INTEGER` | `NOT NULL` | 1-indexed PDF page number. |
| `chunk_index` | `INTEGER` | `NOT NULL` | Sequential chunk index within document. |
| `token_estimate` | `INTEGER` | `NOT NULL` | Approximate token count. |
| `content_preview` | `TEXT` | `NOT NULL` | Full or preview chunk text for citation verification. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

### 2.5 `route_assessment_requests`
Stores each route analysis request and its HITL/workflow status.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | |
| `agent_run_id` | `UUID` | `FK -> agent_runs.id`, `NULLABLE` | |
| `origin_text` | `VARCHAR(300)` | `NOT NULL` | User input string. |
| `origin_lat` | `DOUBLE PRECISION` | `NULLABLE` | Null until Location Verification resolves. |
| `origin_lng` | `DOUBLE PRECISION` | `NULLABLE` | |
| `destination_text` | `VARCHAR(300)` | `NOT NULL` | User input string. |
| `destination_lat` | `DOUBLE PRECISION` | `NULLABLE` | |
| `destination_lng` | `DOUBLE PRECISION` | `NULLABLE` | |
| `vehicle_profile` | `VARCHAR(30)` | `NOT NULL`, default `'passenger_car'` | Enum `VehicleProfile`. |
| `status` | `VARCHAR(30)` | `NOT NULL`, default `'running'`, `INDEX` | `running` \| `waiting_human` \| `completed` \| `failed`. |
| `interrupt_payload_json` | `JSONB` | `NULLABLE` | Pending clarification options when `waiting_human`. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |
| `completed_at` | `TIMESTAMPTZ` | `NULLABLE` | |

### 2.6 `route_candidates`
Stores each OSRM candidate route and its deterministic risk scoring details.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | |
| `assessment_request_id` | `UUID` | `FK -> route_assessment_requests.id ON DELETE CASCADE`, `INDEX` | |
| `route_index` | `INTEGER` | `NOT NULL` | OSRM index (`0, 1, 2...`). |
| `rank_order` | `INTEGER` | `NOT NULL` | `1` = best ranked candidate after hazard risk scoring. |
| `distance_meters` | `DOUBLE PRECISION` | `NOT NULL` | OSRM total distance. |
| `duration_seconds` | `DOUBLE PRECISION` | `NOT NULL` | OSRM base duration (without live traffic). |
| `composite_cost` | `DOUBLE PRECISION` | `NOT NULL` | Deterministic ranking score: `duration_seconds * (1 + risk_score / 35.0)`. |
| `geometry_geojson` | `JSONB` | `NOT NULL` | GeoJSON `LineString` object. |
| `geom` | `GEOGRAPHY(LINESTRING, 4326)` | `NOT NULL`, `GIST INDEX` | Spatial geometry for route-hazard indexing. |
| `risk_score` | `DOUBLE PRECISION` | `NOT NULL` | Deterministic `0.0–100.0`. |
| `risk_level` | `VARCHAR(20)` | `NOT NULL` | `low` \| `moderate` \| `high` \| `critical` \| `undetermined`. |
| `assessment_status` | `VARCHAR(40)` | `NOT NULL` | Controlled enum (`reported_hazard_detected`, `no_reported_hazards_found`, etc.). |
| `matched_hazards_json` | `JSONB` | `NOT NULL`, default `'[]'` | Array of matched hazards with `hazard_id`, `distance_meters`, `penalty_points`. |
| `explanation_summary` | `TEXT` | `NOT NULL` | Concise rationale why route was flagged or ranked. |

### 2.7 `route_assessment_reports`
Stores the final verified assessment dossier for a route request.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK` | |
| `assessment_request_id` | `UUID` | `UNIQUE`, `FK -> route_assessment_requests.id ON DELETE CASCADE` | |
| `recommended_route_id` | `UUID` | `FK -> route_candidates.id`, `NULLABLE` | Null if insufficient information. |
| `overall_status` | `VARCHAR(40)` | `NOT NULL` | Controlled `AssessmentStatus` enum. |
| `executive_summary` | `TEXT` | `NOT NULL` | Verified assessment narrative. |
| `safety_recommendations_json` | `JSONB` | `NOT NULL`, default `'[]'` | Actionable items grounded in RAG & hazards. |
| `rag_citations_json` | `JSONB` | `NOT NULL`, default `'[]'` | Verified citations (`document_id`, `filename`, `page_number`, `chunk_id`, `quote`). |
| `verification_verdict` | `VARCHAR(30)` | `NOT NULL` | `approved` \| `approved_with_caveats` \| `blocked_insufficient_data`. |
| `verification_warnings_json` | `JSONB` | `NOT NULL`, default `'[]'` | Missing evidence, unverified hazards, or disclaimers. |
| `data_completeness_score` | `DOUBLE PRECISION` | `NOT NULL` | `0.0–1.0` completeness metric. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | |

### 2.8 `agent_runs` & `agent_step_logs`
Powers the Agent Activity Center and workflow auditability.

**`agent_runs`:**
- `id` (`UUID`, PK)
- `thread_id` (`VARCHAR(120)`, `UNIQUE`, `NOT NULL`, `INDEX`)
- `workflow_mode` (`VARCHAR(30)`, `NOT NULL`) — `hazard_intake` | `route_assessment`
- `status` (`VARCHAR(30)`, `NOT NULL`, `INDEX`) — `running` | `waiting_human` | `completed` | `failed`
- `input_payload_json` (`JSONB`, `NOT NULL`)
- `final_state_summary_json` (`JSONB`, `NULLABLE`)
- `error_message` (`TEXT`, `NULLABLE`)
- `started_at` (`TIMESTAMPTZ`, `NOT NULL`, default `now()`)
- `finished_at` (`TIMESTAMPTZ`, `NULLABLE`)

**`agent_step_logs`:**
- `id` (`UUID`, PK)
- `agent_run_id` (`UUID`, `FK -> agent_runs.id ON DELETE CASCADE`, `INDEX`)
- `step_order` (`INTEGER`, `NOT NULL`)
- `node_name` (`VARCHAR(60)`, `NOT NULL`) — `supervisor`, `hazard_detection`, `location_verification`, `rag_knowledge`, `route_planning`, `risk_assessment`, `verification`, `human_clarification`
- `execution_group` (`VARCHAR(40)`, `NULLABLE`) — Shared label for parallel superstep branches (e.g., `parallel_route_and_rag`).
- `status` (`VARCHAR(20)`, `NOT NULL`) — `started` | `completed` | `interrupted` | `failed` | `skipped`
- `duration_ms` (`INTEGER`, `NULLABLE`)
- `input_summary_json` (`JSONB`, `NOT NULL`, default `'{}'`)
- `output_summary_json` (`JSONB`, `NOT NULL`, default `'{}'`)
- `error_message` (`TEXT`, `NULLABLE`)
- `created_at` (`TIMESTAMPTZ`, `NOT NULL`, default `now()`)

---

## 3. Indexing & Migration Strategy

1. **PostGIS GiST Indexes:** `hazard_reports.geom` and `route_candidates.geom` MUST have GiST spatial indexes for fast corridor queries.
2. **Composite Filter Index:** `hazard_reports (lifecycle_status, verification_status, severity)` supports fast Incident Management and Dashboard filtering.
3. **Alembic Migrations:** Initial migration enables `CREATE EXTENSION IF NOT EXISTS postgis;` before creating spatial tables.
4. **LangGraph Checkpointer Tables:** `langgraph-checkpoint-postgres` (`PostgresSaver.setup()`) initializes its checkpoint tables in the same PostgreSQL database under a dedicated migration/lifespan step.

