export type HazardType =
  | "flooding"
  | "accident"
  | "road_blockage"
  | "construction"
  | "pothole_damage"
  | "fallen_tree"
  | "other";

export type HazardSeverity = "low" | "medium" | "high" | "critical";
export type VerificationStatus =
  | "unverified"
  | "verified"
  | "rejected"
  | "needs_clarification";
export type LifecycleStatus = "active" | "resolved" | "expired";
export type WorkflowMode = "hazard_intake" | "route_assessment";
export type WorkflowRunStatus = "running" | "waiting_human" | "completed" | "failed";

export interface HazardResponse {
  id: string;
  title: string;
  description: string;
  hazard_type: HazardType;
  severity: HazardSeverity;
  verification_status: VerificationStatus;
  lifecycle_status: LifecycleStatus;
  latitude: number;
  longitude: number;
  address_text: string | null;
  area_name: string | null;
  affected_lanes: string | null;
  passability: string | null;
  reporter_type: string;
  is_simulated: boolean;
  confidence_score: number;
  missing_fields_json: string[];
  agent_run_id: string | null;
  reported_at: string;
  expires_at: string | null;
  verified_by: string | null;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedHazardResponse {
  total: number;
  limit: number;
  offset: number;
  items: HazardResponse[];
}

export interface HazardVerificationEvent {
  id: string;
  hazard_id: string;
  previous_status: string;
  new_status: string;
  actor: string;
  rationale: string | null;
  created_at: string;
}

export interface HazardDetailResponse extends HazardResponse {
  verification_events: HazardVerificationEvent[];
}

export interface HazardIntakeRequest {
  description: string;
  title?: string;
  hazard_type?: HazardType;
  severity?: HazardSeverity;
  location_text?: string;
  area_name?: string;
  affected_lanes?: string;
  passability?: "passable_with_caution" | "blocked_for_cars" | "impassable" | "unknown";
  latitude?: number;
  longitude?: number;
  reporter_type?: "driver" | "emergency_team" | "operator" | "system_seed";
  is_simulated?: boolean;
}

export interface LocationCandidate {
  label: string;
  lat: number;
  lng: number;
  confidence: number;
}

export interface HazardIntakeResponse {
  status: "completed" | "waiting_human" | "failed";
  thread_id: string;
  agent_run_id: string;
  interrupt?: { type?: string; field?: "hazard"; prompt?: string; candidates?: LocationCandidate[] } | null;
  hazard?: HazardResponse | null;
}

export type AssessmentStatus = "reported_hazard_detected" | "no_reported_hazards_found" | "insufficient_information" | "requires_human_verification";
export type VehicleProfile = "passenger_car" | "ambulance" | "heavy_truck" | "motorcycle";

export interface RouteMatchedHazard {
  hazard_id: string; title: string; hazard_type: string; severity: string;
  verification_status: string; is_simulated: boolean; distance_meters: number; penalty_points: number;
}
export interface RouteCandidate {
  id: string; route_index: number; rank_order: number; distance_meters: number; duration_seconds: number;
  composite_cost: number; geometry_geojson: GeoJSON.Geometry; risk_score: number; risk_level: string;
  assessment_status: AssessmentStatus; matched_hazards: RouteMatchedHazard[]; explanation_summary: string;
}
export interface RouteCitation {
  document_id: string; document_title: string; filename: string; page_number: number; chunk_id: string;
  relevance_score: number; quote: string;
}
export interface RouteAssessmentResponse {
  assessment_id: string; agent_run_id: string | null; thread_id: string | null;
  status: WorkflowRunStatus; origin: { label: string; lat: number; lng: number } | null;
  destination: { label: string; lat: number; lng: number } | null; vehicle_profile: VehicleProfile;
  overall_status: AssessmentStatus | null;
  interrupt: { type?: string; field?: "origin" | "destination"; prompt?: string; candidates?: LocationCandidate[] } | null;
  candidates: RouteCandidate[];
  report: null | { recommended_route_id: string | null; overall_status: AssessmentStatus; executive_summary: string;
    safety_recommendations: string[]; rag_citations: RouteCitation[]; verification_verdict: string;
    verification_warnings: string[]; data_completeness_score: number; created_at: string };
}

export interface AgentStepLog {
  id: string; step_order: number; node_name: string; execution_group: string | null; status: string;
  duration_ms: number | null; input_summary_json: Record<string, unknown>; output_summary_json: Record<string, unknown>;
  error_message: string | null; created_at: string;
}
export interface AgentRunDetail extends AgentRunSummary {
  input_payload_json: Record<string, unknown>; final_state_summary_json: Record<string, unknown> | null; steps: AgentStepLog[];
}

export type KnowledgeCategory = "road_safety_guidelines" | "traffic_regulations" | "flood_safety_guidelines" | "emergency_response_procedures" | "road_infrastructure_docs" | "emergency_vehicle_guidelines";
export interface KnowledgeDocument {
  id: string; title: string; filename: string; category: KnowledgeCategory; page_count: number; chunk_count: number;
  ingestion_status: "processing" | "indexed" | "failed"; error_message: string | null; is_simulated_sample: boolean;
  uploaded_at: string; updated_at: string;
}
export interface KnowledgeChunk {
  id: string; document_id: string; chroma_id: string; page_number: number; chunk_index: number;
  token_estimate: number; content_preview: string; created_at: string;
}
export interface KnowledgeSearchResponse {
  query: string; rag_sufficient: boolean; answer: string;
  citations: RouteCitation[];
}

export interface AgentRunSummary {
  id: string;
  thread_id: string;
  workflow_mode: WorkflowMode;
  status: WorkflowRunStatus;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface SubsystemStatus {
  status: "ok" | "degraded" | "unavailable" | "unconfigured";
  detail: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app_name: string;
  version: string;
  environment: "development" | "test" | "staging" | "production";
  subsystems: Record<string, SubsystemStatus>;
}

export interface ErrorResponse {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
    request_id: string;
  };
}
