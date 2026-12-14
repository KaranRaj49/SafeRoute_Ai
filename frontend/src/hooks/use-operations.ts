import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { operationsApi } from "../api/operations";
import type { HazardFilters } from "../api/operations";
import type { HazardIntakeRequest, KnowledgeCategory, LocationCandidate, VehicleProfile } from "../types/backend";
import { useMutation, useQueryClient } from "@tanstack/react-query";

export const operationsKeys = {
  incidents: ["operations", "incidents"] as const,
  agentRuns: ["operations", "agent-runs"] as const,
  health: ["operations", "health"] as const,
};

export function useActiveIncidents() {
  return useQuery({
    queryKey: operationsKeys.incidents,
    queryFn: operationsApi.getActiveIncidents,
    staleTime: 30_000,
    retry: 1,
  });
}

export function useRecentAgentRuns() {
  return useQuery({
    queryKey: operationsKeys.agentRuns,
    queryFn: operationsApi.getRecentAgentRuns,
    staleTime: 20_000,
    retry: 1,
  });
}

export function useBackendHealth() {
  return useQuery({
    queryKey: operationsKeys.health,
    queryFn: operationsApi.getHealth,
    staleTime: 20_000,
    retry: 1,
  });
}

export function useIncidents(filters: HazardFilters) {
  return useQuery({
    queryKey: [...operationsKeys.incidents, filters],
    queryFn: () => operationsApi.getIncidents(filters),
    staleTime: 15_000,
    retry: 1,
  });
}

export function useIncident(id: string | null) {
  return useQuery({
    queryKey: [...operationsKeys.incidents, "detail", id],
    queryFn: () => operationsApi.getIncident(id!),
    enabled: Boolean(id),
    retry: 1,
  });
}

export function useCreateIncident() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (payload: HazardIntakeRequest) => operationsApi.createIncident(payload),
    onSuccess: () => client.invalidateQueries({ queryKey: operationsKeys.incidents }),
  });
}

export function useResumeIncident() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ threadId, candidate }: { threadId: string; candidate: LocationCandidate }) =>
      operationsApi.resumeIncident(threadId, candidate),
    onSuccess: () => client.invalidateQueries({ queryKey: operationsKeys.incidents }),
  });
}

export function useAnalyzeRoute() {
  return useMutation({ mutationFn: (payload: { origin_text: string; origin_lat?: number; origin_lng?: number; destination_text: string; destination_lat?: number; destination_lng?: number; vehicle_profile: VehicleProfile }) => operationsApi.analyzeRoute(payload) });
}

export function useResumeRoute() {
  return useMutation({ mutationFn: ({ threadId, field, candidate }: { threadId: string; field: "origin" | "destination"; candidate: LocationCandidate }) => operationsApi.resumeRoute(threadId, field, candidate) });
}

export function useAgentRunDetail(id: string | null, live = false) {
  return useQuery({
    queryKey: ["operations", "agent-run", id],
    queryFn: () => operationsApi.getAgentRun(id!),
    enabled: Boolean(id),
    retry: 1,
    refetchInterval: live ? 5_000 : false,
  });
}

export function useAgentRuns() {
  return useQuery({
    queryKey: operationsKeys.agentRuns,
    queryFn: operationsApi.getRecentAgentRuns,
    staleTime: 5_000,
    retry: 1,
    refetchInterval: 10_000,
  });
}

export const knowledgeKeys = {
  documents: ["knowledge", "documents"] as const,
  chunks: (id: string | null) => ["knowledge", "chunks", id] as const,
  search: ["knowledge", "search"] as const,
};

export function useKnowledgeDocuments() {
  return useQuery({ queryKey: knowledgeKeys.documents, queryFn: () => operationsApi.listKnowledgeDocuments(), staleTime: 15_000, retry: 1, refetchInterval: (query) => query.state.data?.some((doc) => doc.ingestion_status === "processing") ? 5_000 : false });
}

export function useKnowledgeChunks(id: string | null) {
  return useInfiniteQuery({
    queryKey: knowledgeKeys.chunks(id),
    queryFn: ({ pageParam }) => operationsApi.getKnowledgeChunks(id!, pageParam),
    initialPageParam: 0,
    getNextPageParam: (lastPage) => lastPage.offset + lastPage.items.length < lastPage.total ? lastPage.offset + lastPage.items.length : undefined,
    enabled: Boolean(id),
    retry: 1,
  });
}

export function useUploadKnowledgeDocument() {
  const client = useQueryClient();
  return useMutation({ mutationFn: ({ file, title, category }: { file: File; title: string; category: KnowledgeCategory }) => operationsApi.uploadKnowledgeDocument(file, title, category), onSuccess: () => client.invalidateQueries({ queryKey: knowledgeKeys.documents }) });
}

export function useSearchKnowledge() {
  return useMutation({ mutationFn: (payload: { query: string; category?: KnowledgeCategory; top_k: number }) => operationsApi.searchKnowledge(payload) });
}

export function useSavedRouteAssessment(id: string | null) {
  return useQuery({ queryKey: ["operations", "route-assessment", id], queryFn: () => operationsApi.getRouteAssessment(id!), enabled: Boolean(id), retry: 1 });
}
