import { Suspense, lazy } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/app-shell";
import { DashboardPage } from "./pages/dashboard-page";

const LiveMapPage = lazy(() => import("./pages/live-map-page").then((module) => ({ default: module.LiveMapPage })));
const ReportHazardPage = lazy(() => import("./pages/report-hazard-page").then((module) => ({ default: module.ReportHazardPage })));
const IncidentsPage = lazy(() => import("./pages/incidents-page").then((module) => ({ default: module.IncidentsPage })));
const RouteIntelligencePage = lazy(() => import("./pages/route-intelligence-page").then((module) => ({ default: module.RouteIntelligencePage })));
const AgentCommandPage = lazy(() => import("./pages/agent-command-page").then((module) => ({ default: module.AgentCommandPage })));
const KnowledgeCenterPage = lazy(() => import("./pages/knowledge-center-page").then((module) => ({ default: module.KnowledgeCenterPage })));
const RouteReportsPage = lazy(() => import("./pages/route-reports-page").then((module) => ({ default: module.RouteReportsPage })));
const SettingsPage = lazy(() => import("./pages/settings-page").then((module) => ({ default: module.SettingsPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { refetchOnWindowFocus: false },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Suspense fallback={<div className="page-route-loading">Loading operations page…</div>}>
          <Routes>
            <Route element={<AppShell />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="overview" element={<Navigate to="/dashboard" replace />} />
              <Route path="map" element={<LiveMapPage />} />
              <Route path="report" element={<ReportHazardPage />} />
              <Route path="routes" element={<RouteIntelligencePage />} />
              <Route path="agents" element={<AgentCommandPage />} />
              <Route path="knowledge" element={<KnowledgeCenterPage />} />
              <Route path="incidents" element={<IncidentsPage />} />
              <Route path="reports" element={<RouteReportsPage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Route>
          </Routes>
        </Suspense>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
