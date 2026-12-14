import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { LiveMapPage } from "./live-map-page";
import { ReportHazardPage } from "./report-hazard-page";
import { IncidentsPage } from "./incidents-page";
import { RouteIntelligencePage } from "./route-intelligence-page";
import { AgentCommandPage } from "./agent-command-page";
import { KnowledgeCenterPage } from "./knowledge-center-page";
import { RouteReportsPage } from "./route-reports-page";
import { SettingsPage } from "./settings-page";
import { rememberAssessment } from "../lib/assessment-history";
import type { HazardDetailResponse, HazardResponse } from "../types/backend";
import { MemoryRouter } from "react-router-dom";

const mocks = vi.hoisted(() => ({
  useIncidents: vi.fn(), useIncident: vi.fn(), useCreateIncident: vi.fn(), useResumeIncident: vi.fn(),
  useAnalyzeRoute: vi.fn(), useResumeRoute: vi.fn(), useAgentRuns: vi.fn(), useAgentRunDetail: vi.fn(),
  useKnowledgeDocuments: vi.fn(), useKnowledgeChunks: vi.fn(), useUploadKnowledgeDocument: vi.fn(), useSearchKnowledge: vi.fn(),
  useSavedRouteAssessment: vi.fn(), useBackendHealth: vi.fn(), getRouteAssessment: vi.fn(),
}));

vi.mock("../hooks/use-operations", () => ({
  useIncidents: mocks.useIncidents,
  useIncident: mocks.useIncident,
  useCreateIncident: mocks.useCreateIncident,
  useResumeIncident: mocks.useResumeIncident,
  useAnalyzeRoute: mocks.useAnalyzeRoute,
  useResumeRoute: mocks.useResumeRoute,
  useAgentRuns: mocks.useAgentRuns,
  useAgentRunDetail: mocks.useAgentRunDetail,
  useKnowledgeDocuments: mocks.useKnowledgeDocuments,
  useKnowledgeChunks: mocks.useKnowledgeChunks,
  useUploadKnowledgeDocument: mocks.useUploadKnowledgeDocument,
  useSearchKnowledge: mocks.useSearchKnowledge,
  useSavedRouteAssessment: mocks.useSavedRouteAssessment,
  useBackendHealth: mocks.useBackendHealth,
}));
vi.mock("../api/operations", () => ({ operationsApi: { getRouteAssessment: mocks.getRouteAssessment } }));
vi.mock("../components/hazards/hazard-map", () => ({
  HazardMap: ({ onPick }: { onPick?: (lat: number, lng: number) => void }) => <div aria-label="map"><button type="button" onClick={() => onPick?.(24.9, 67.1)}>Pick map location</button></div>,
}));

const hazard: HazardResponse = {
  id: "haz-123", title: "Nipa road flooding", description: "Standing water blocks the left lane.", hazard_type: "flooding", severity: "high",
  verification_status: "unverified", lifecycle_status: "active", latitude: 24.9, longitude: 67.1, address_text: "Nipa Chowrangi", area_name: "Gulshan",
  affected_lanes: null, passability: "blocked_for_cars", reporter_type: "driver", is_simulated: true, confidence_score: 0.8, missing_fields_json: [], agent_run_id: null,
  reported_at: "2026-12-10T09:00:00Z", expires_at: null, verified_by: null, verified_at: null, created_at: "2026-12-10T09:00:00Z", updated_at: "2026-12-10T09:00:00Z",
};
const detail: HazardDetailResponse = { ...hazard, verification_events: [] };
const list = { data: { total: 1, limit: 100, offset: 0, items: [hazard] }, isPending: false, isError: false, error: null, refetch: vi.fn() };

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  mocks.useIncidents.mockReturnValue(list);
  mocks.useIncident.mockReturnValue({ data: detail, isPending: false, isError: false, error: null, refetch: vi.fn() });
  mocks.useCreateIncident.mockReturnValue({ mutate: vi.fn(), data: undefined, error: null, isPending: false });
  mocks.useResumeIncident.mockReturnValue({ mutate: vi.fn(), data: undefined, error: null, isPending: false });
  mocks.useAnalyzeRoute.mockReturnValue({ mutate: vi.fn(), data: undefined, error: null, isPending: false, reset: vi.fn() });
  mocks.useResumeRoute.mockReturnValue({ mutate: vi.fn(), data: undefined, error: null, isPending: false, reset: vi.fn() });
  mocks.useAgentRuns.mockReturnValue({ data: [], isPending: false, isError: false, error: null, refetch: vi.fn() });
  mocks.useAgentRunDetail.mockReturnValue({ data: undefined, isPending: false, isError: false, error: null, refetch: vi.fn() });
  mocks.useKnowledgeDocuments.mockReturnValue({ data: [], isPending: false, isError: false, error: null, refetch: vi.fn() });
  mocks.useKnowledgeChunks.mockReturnValue({ data: undefined, isPending: false, isError: false, error: null, refetch: vi.fn(), hasNextPage: false, isFetchingNextPage: false, fetchNextPage: vi.fn() });
  mocks.useUploadKnowledgeDocument.mockReturnValue({ mutate: vi.fn(), data: undefined, error: null, isPending: false });
  mocks.useSearchKnowledge.mockReturnValue({ mutate: vi.fn(), data: undefined, error: null, isPending: false, reset: vi.fn() });
  mocks.useSavedRouteAssessment.mockReturnValue({ data: undefined, isPending: false, isFetching: false, isError: false, error: null, refetch: vi.fn() });
  mocks.useBackendHealth.mockReturnValue({ data: { status: "ok", app_name: "SafeRoute AI", version: "1.0.0", environment: "test", subsystems: { database: { status: "ok", detail: "PostgreSQL connected" }, chroma: { status: "unconfigured", detail: null } } }, isPending: false, isError: false, error: null, isFetching: false, refetch: vi.fn() });
});
afterEach(cleanup);

describe("Phase 2 pages", () => {
  it("loads the Live Hazard Map and exposes API backed filters", () => {
    render(<LiveMapPage />);
    expect(screen.getByRole("heading", { name: "Live hazard map" })).toBeInTheDocument();
    expect(screen.getByLabelText("map")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Severity"), { target: { value: "high" } });
    expect(mocks.useIncidents).toHaveBeenLastCalledWith(expect.objectContaining({ severity: "high" }));
  });

  it("validates and submits a real hazard intake payload", async () => {
    render(<ReportHazardPage />);
    const mutate = mocks.useCreateIncident.mock.results[0]?.value.mutate as ReturnType<typeof vi.fn>;
    fireEvent.click(screen.getByRole("button", { name: "Submit hazard report" }));
    expect(mutate).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText(/What did you observe/), { target: { value: "Flood water across both lanes" } });
    fireEvent.change(screen.getByLabelText("Location or landmark"), { target: { value: "Nipa Chowrangi" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Pick map location" }).at(-1)!);
    fireEvent.click(screen.getByRole("button", { name: "Submit hazard report" }));
    await waitFor(() => expect(mutate).toHaveBeenCalledWith(expect.objectContaining({ description: "Flood water across both lanes", location_text: "Nipa Chowrangi", latitude: 24.9, longitude: 67.1, is_simulated: false })));
  });

  it("filters and opens incident detail in management", () => {
    render(<MemoryRouter><IncidentsPage /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Incident management" })).toBeInTheDocument();
    expect(screen.getAllByText("Nipa road flooding").length).toBeGreaterThan(0);
    fireEvent.change(screen.getByLabelText("Search incidents"), { target: { value: "not found" } });
    expect(screen.getByText("No incidents found")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Search incidents"), { target: { value: "Nipa" } });
    fireEvent.click(screen.getByRole("button", { name: "View Nipa road flooding" }));
    expect(screen.getByText("Verification history")).toBeInTheDocument();
    expect(screen.getByText("No verification events have been recorded for this incident.")).toBeInTheDocument();
    expect(screen.getByText(/Verification, rejection, resolution, and reopen actions are not exposed/)).toBeInTheDocument();
  });

  it("submits route analysis without fabricating route data", () => {
    render(<RouteIntelligencePage />);
    fireEvent.change(screen.getByLabelText(/Origin/), { target: { value: "Gulshan-e-Iqbal" } });
    fireEvent.change(screen.getByLabelText(/Destination/), { target: { value: "Shahrah-e-Faisal" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyse alternatives" }));
    expect(mocks.useAnalyzeRoute.mock.results[0]?.value.mutate).toHaveBeenCalledWith({ origin_text: "Gulshan-e-Iqbal", destination_text: "Shahrah-e-Faisal", vehicle_profile: "passenger_car" });
    expect(screen.getByText("Route alternatives will appear here")).toBeInTheDocument();
  });

  it("renders returned route scores, proximity evidence, and citations", () => {
    const assessment = {
      assessment_id: "assessment-1", agent_run_id: "run-1", thread_id: "thread-1", status: "completed",
      origin: { label: "Gulshan", lat: 24.9, lng: 67.1 }, destination: { label: "Shahrah-e-Faisal", lat: 24.86, lng: 67.05 },
      vehicle_profile: "passenger_car", overall_status: "reported_hazard_detected", interrupt: null,
      candidates: [{ id: "candidate-1", route_index: 1, rank_order: 1, distance_meters: 4210, duration_seconds: 720, composite_cost: 1680,
        geometry_geojson: { type: "LineString", coordinates: [[67.1,24.9],[67.05,24.86]] }, risk_score: 27.5, risk_level: "moderate",
        assessment_status: "reported_hazard_detected", explanation_summary: "One reported flooding hazard is 142 meters from this route.",
        matched_hazards: [{ hazard_id: "haz-123", title: "Nipa road flooding", hazard_type: "flooding", severity: "high", verification_status: "unverified", is_simulated: true, distance_meters: 142.4, penalty_points: 27.5 }] }],
      report: { recommended_route_id: "candidate-1", overall_status: "reported_hazard_detected", executive_summary: "A reported hazard is near this route.", safety_recommendations: [],
        rag_citations: [{ document_id: "doc-1", document_title: "Flood Response Guide", filename: "flood.pdf", page_number: 4, chunk_id: "doc-1-p4-c1", relevance_score: .9, quote: "Use caution near flood water." }],
        verification_verdict: "approved_with_caveats", verification_warnings: ["Incident is simulated."], data_completeness_score: .75, created_at: "2026-12-10T09:00:00Z" },
    };
    mocks.useAnalyzeRoute.mockReturnValue({ mutate: vi.fn(), data: assessment, error: null, isPending: false, reset: vi.fn() });
    render(<RouteIntelligencePage />);
    expect(screen.getByText("4.21 km")).toBeInTheDocument();
    expect(screen.getByText("12 min")).toBeInTheDocument();
    expect(screen.getByText("27.5 / 100")).toBeInTheDocument();
    expect(screen.getByText(/142 m from route/)).toBeInTheDocument();
    expect(screen.getByText("Flood Response Guide")).toBeInTheDocument();
    expect(screen.getByText("Page 4")).toBeInTheDocument();
  });

  it("shows only persisted agent steps and their returned results", () => {
    const run = { id: "run-1", thread_id: "thread-1", workflow_mode: "route_assessment", status: "completed", error_message: null, started_at: "2026-12-10T09:00:00Z", finished_at: "2026-12-10T09:01:00Z" };
    mocks.useAgentRuns.mockReturnValue({ data: [run], isPending: false, isError: false, error: null, refetch: vi.fn() });
    mocks.useAgentRunDetail.mockReturnValue({ data: { ...run, input_payload_json: {}, final_state_summary_json: { status: "completed" }, steps: [{ id: "step-1", step_order: 1, node_name: "rag_knowledge_node", execution_group: "parallel", status: "completed", duration_ms: 42, input_summary_json: {}, output_summary_json: { rag_sufficient: false, citations: [] }, error_message: null, created_at: run.started_at }] }, isPending: false, isError: false, error: null, refetch: vi.fn() });
    const { container } = render(<AgentCommandPage />);
    expect(screen.getByText("Supervisor managed workflow")).toBeInTheDocument();
    expect(screen.getByText("RAG retrieval activity")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /RAG Road Knowledge Agent/ }));
    expect(container.textContent).toContain("rag_sufficient");
    expect(screen.queryByText("Hazard Detection Agent")).not.toBeInTheDocument();
  });

  it("validates PDF upload and renders page cited knowledge results", async () => {
    const result = { query: "flood driving", rag_sufficient: true, answer: "Use the retrieved flood guidance.", citations: [{ document_id: "doc-1", document_title: "Flood Response Guide", filename: "flood.pdf", page_number: 4, chunk_id: "chunk-4", relevance_score: .91, quote: "Avoid entering moving floodwater." }] };
    const document = { id: "doc-1", title: "Flood Response Guide", filename: "flood.pdf", category: "flood_safety_guidelines", page_count: 12, chunk_count: 24, ingestion_status: "indexed", error_message: null, is_simulated_sample: false, uploaded_at: "2026-12-10T09:00:00Z", updated_at: "2026-12-10T09:00:00Z" };
    mocks.useKnowledgeDocuments.mockReturnValue({ data: [document], isPending: false, isError: false, error: null, refetch: vi.fn() });
    mocks.useSearchKnowledge.mockReturnValue({ mutate: vi.fn(), data: result, error: null, isPending: false, reset: vi.fn() });
    render(<KnowledgeCenterPage />);
    const user = userEvent.setup();
    const fileInput = screen.getByLabelText(/PDF file/) as HTMLInputElement;
    await user.upload(fileInput, new File(["not a pdf"], "notes.txt", { type: "text/plain" }), { applyAccept: false });
    fireEvent.submit(fileInput.closest("form")!);
    expect(screen.getByRole("alert")).toHaveTextContent("Choose a PDF file");
    fireEvent.change(screen.getByLabelText(/Search question/), { target: { value: "flood driving" } });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(mocks.useSearchKnowledge.mock.results[0]?.value.mutate).toHaveBeenCalledWith({ query: "flood driving", category: undefined, top_k: 5 });
    expect(screen.getByText(/24 chunks/)).toBeInTheDocument();
    expect(screen.getAllByText("Flood Response Guide")).toHaveLength(2);
    expect(screen.getByText("Page 4")).toBeInTheDocument();
    expect(screen.getByText("Avoid entering moving floodwater.")).toBeInTheDocument();
  });

  it("saves profile and application preferences locally and shows backend configuration", () => {
    render(<SettingsPage />);
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "Night Operations" } });
    fireEvent.click(screen.getByRole("button", { name: "Save preferences" }));
    expect(JSON.parse(window.localStorage.getItem("saferoute.frontend.preferences.v1") ?? "{}")).toMatchObject({ displayName: "Night Operations" });
    expect(screen.getByText("PostgreSQL connected")).toBeInTheDocument();
    expect(screen.getByText("1.0.0")).toBeInTheDocument();
  });

  it("opens local route history by fetching the saved report by ID", () => {
    const assessment = { assessment_id: "assessment-history-1", agent_run_id: "run-1", thread_id: "thread-1", status: "completed", origin: { label: "Origin", lat: 24.9, lng: 67.1 }, destination: { label: "Destination", lat: 24.8, lng: 67.2 }, vehicle_profile: "ambulance", overall_status: "no_reported_hazards_found", interrupt: null, candidates: [], report: { recommended_route_id: null, overall_status: "no_reported_hazards_found", executive_summary: "No reported hazards found in available data.", safety_recommendations: [], rag_citations: [], verification_verdict: "approved_with_caveats", verification_warnings: [], data_completeness_score: .75, created_at: "2026-12-10T10:00:00Z" } };
    rememberAssessment(assessment);
    mocks.useSavedRouteAssessment.mockImplementation((id: string | null) => ({ data: id ? assessment : undefined, isPending: false, isFetching: false, isError: false, error: null, refetch: vi.fn() }));
    render(<RouteReportsPage />);
    fireEvent.click(screen.getByRole("button", { name: /Origin.*Destination/ }));
    expect(mocks.useSavedRouteAssessment).toHaveBeenLastCalledWith("assessment-history-1");
    expect(screen.getByText("No reported hazards found in available data.")).toBeInTheDocument();
    expect(screen.getByText(/This browser also lists assessments/)).toBeInTheDocument();
  });
});
