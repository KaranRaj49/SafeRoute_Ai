import { apiClient } from "./client";
import type { AgentRunDetail, AgentRunSummary, HazardDetailResponse, HazardIntakeRequest, HazardIntakeResponse, HealthResponse, PaginatedHazardResponse, VerificationStatus, HazardType, HazardSeverity, LifecycleStatus, LocationCandidate, RouteAssessmentResponse, VehicleProfile, KnowledgeCategory, KnowledgeDocument, KnowledgeSearchResponse, KnowledgeChunk } from "../types/backend";

export interface HazardFilters {
  hazard_type?: HazardType;
  severity?: HazardSeverity;
  verification_status?: VerificationStatus;
  lifecycle_status?: LifecycleStatus;
  include_simulated?: boolean;
  limit?: number;
  offset?: number;
}

export const operationsApi = {
  async getActiveIncidents(): Promise<PaginatedHazardResponse> {
    const response = await apiClient.get<PaginatedHazardResponse>("hazards", {
      params: { limit: 100, offset: 0, include_simulated: true },
    });
    return response.data;
  },

  async getIncidents(filters: HazardFilters = {}): Promise<PaginatedHazardResponse> {
    const response = await apiClient.get<PaginatedHazardResponse>("hazards", {
      params: { limit: 100, offset: 0, include_simulated: true, ...filters },
    });
    return response.data;
  },

  async getIncident(id: string): Promise<HazardDetailResponse> {
    const response = await apiClient.get<HazardDetailResponse>(`hazards/${encodeURIComponent(id)}`);
    return response.data;
  },

  async createIncident(payload: HazardIntakeRequest): Promise<HazardIntakeResponse> {
    const response = await apiClient.post<HazardIntakeResponse>("hazards/intake", payload);
    return response.data;
  },

  async resumeIncident(threadId: string, selectedCandidate: LocationCandidate): Promise<HazardIntakeResponse> {
    const response = await apiClient.post<HazardIntakeResponse>(
      `hazards/intake/${encodeURIComponent(threadId)}/resume`,
      { field: "hazard", selected_candidate: selectedCandidate },
    );
    return response.data;
  },

  async getRouteAssessment(id: string): Promise<RouteAssessmentResponse> {
    const response = await apiClient.get<RouteAssessmentResponse>(`routes/assessments/${encodeURIComponent(id)}`);
    return response.data;
  },

  async analyzeRoute(payload: { origin_text: string; origin_lat?: number; origin_lng?: number; destination_text: string; destination_lat?: number; destination_lng?: number; vehicle_profile: VehicleProfile }): Promise<RouteAssessmentResponse> {
    const response = await apiClient.post<RouteAssessmentResponse>("routes/assess", payload);
    return response.data;
  },

  async resumeRoute(threadId: string, field: "origin" | "destination", candidate: LocationCandidate): Promise<RouteAssessmentResponse> {
    const response = await apiClient.post<RouteAssessmentResponse>(`routes/assess/${encodeURIComponent(threadId)}/resume`, { field, selected_candidate: candidate });
    return response.data;
  },

  async getAgentRun(id: string): Promise<AgentRunDetail> {
    const response = await apiClient.get<AgentRunDetail>(`agents/runs/${encodeURIComponent(id)}`);
    return response.data;
  },

  async getRecentAgentRuns(): Promise<AgentRunSummary[]> {
    const response = await apiClient.get<AgentRunSummary[]>("agents/runs", {
      params: { limit: 25 },
    });
    return response.data;
  },

  async getHealth(): Promise<HealthResponse> {
    const response = await apiClient.get<HealthResponse>("health");
    return response.data;
  },

  async listKnowledgeDocuments(filters: { category?: KnowledgeCategory; status?: KnowledgeDocument["ingestion_status"] } = {}): Promise<KnowledgeDocument[]> {
    const response = await apiClient.get<KnowledgeDocument[]>("knowledge/documents", { params: filters });
    return response.data;
  },

  async uploadKnowledgeDocument(file: File, title: string, category: KnowledgeCategory): Promise<KnowledgeDocument> {
    const payload = new FormData();
    payload.append("file", file);
    payload.append("title", title);
    payload.append("category", category);
    const response = await apiClient.post<KnowledgeDocument>("knowledge/documents", payload);
    return response.data;
  },

  async getKnowledgeChunks(documentId: string, offset = 0): Promise<{ total: number; limit: number; offset: number; items: KnowledgeChunk[] }> {
    const response = await apiClient.get<{ total: number; limit: number; offset: number; items: KnowledgeChunk[] }>(`knowledge/documents/${encodeURIComponent(documentId)}/chunks`, { params: { limit: 50, offset } });
    return response.data;
  },

  async searchKnowledge(payload: { query: string; category?: KnowledgeCategory; top_k: number }): Promise<KnowledgeSearchResponse> {
    const response = await apiClient.post<KnowledgeSearchResponse>("knowledge/search", payload);
    return response.data;
  },
};
