import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, Clock3, FileText, History, Search, ShieldCheck, Waypoints } from "lucide-react";
import { HazardMap } from "../components/hazards/hazard-map";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { getApiErrorMessage } from "../api/client";
import { useSavedRouteAssessment } from "../hooks/use-operations";
import { readAssessmentHistory, rememberAssessment, type AssessmentHistoryEntry } from "../lib/assessment-history";
import { titleCase } from "../lib/format";
import type { RouteAssessmentResponse } from "../types/backend";

const statusLabels: Record<string, string> = {
  reported_hazard_detected: "Reported hazard detected", no_reported_hazards_found: "No reported hazards found in available data",
  insufficient_information: "Insufficient information", requires_human_verification: "Route requires human verification",
};

export function RouteReportsPage() {
  const [history, setHistory] = useState<AssessmentHistoryEntry[]>(readAssessmentHistory);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [lookup, setLookup] = useState("");
  const [formError, setFormError] = useState("");
  const reportQuery = useSavedRouteAssessment(selectedId);

  useEffect(() => {
    const refresh = () => setHistory(readAssessmentHistory());
    window.addEventListener("saferoute:assessment-history", refresh);
    window.addEventListener("storage", refresh);
    return () => { window.removeEventListener("saferoute:assessment-history", refresh); window.removeEventListener("storage", refresh); };
  }, []);
  useEffect(() => {
    if (reportQuery.data) rememberAssessment(reportQuery.data);
  }, [reportQuery.data]);

  function submitLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    const id = lookup.trim();
    if (!id) { setFormError("Enter an assessment ID returned by SafeRoute AI."); return; }
    setSelectedId(id);
  }

  const report: RouteAssessmentResponse | undefined = reportQuery.data;
  const routeLines = report?.candidates.map((candidate) => ({ id: candidate.id, geometry: candidate.geometry_geojson })) ?? [];

  return <div className="reports-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>ASSESSMENT DOSSIERS</div><h1>Route reports</h1><p className="page-subtitle">Review saved route assessments, route evidence, hazard observations, and verification results.</p></div><Badge tone="teal"><History size={12}/>{history.length} THIS BROWSER</Badge></div>
    <Card className="reports-lookup"><form onSubmit={submitLookup}><div><strong>Open a saved assessment</strong><span>The current API retrieves reports by ID. This browser also lists assessments completed or opened here.</span></div><label className="inline-search"><input aria-label="Assessment ID" value={lookup} onChange={(e) => setLookup(e.target.value)} placeholder="Paste an assessment UUID" required/><Button type="submit" variant="primary" icon={<Search size={14}/>} disabled={reportQuery.isFetching}>Open report</Button></label></form>{formError && <p className="field-error" role="alert">{formError}</p>}</Card>

    <div className="reports-layout"><Card className="reports-history"><div className="section-title"><History size={15}/>Assessment history <Badge>{history.length}</Badge></div>{history.length ? history.map((entry) => <button className={`history-entry ${selectedId === entry.assessment_id ? "history-entry-active" : ""}`} type="button" key={entry.assessment_id} onClick={() => { setLookup(entry.assessment_id); setSelectedId(entry.assessment_id); }}><span className="history-entry-icon"><FileText size={15}/></span><span className="history-entry-copy"><strong>{entry.origin_label} → {entry.destination_label}</strong><small>{titleCase(entry.vehicle_profile)} · {new Date(entry.created_at).toLocaleString()}</small><code>{entry.assessment_id}</code></span><Badge tone={entry.overall_status === "no_reported_hazards_found" ? "green" : entry.overall_status === "reported_hazard_detected" ? "amber" : "neutral"}>{entry.overall_status ? titleCase(entry.overall_status) : "Status unavailable"}</Badge></button>) : <div className="report-history-empty"><History size={23}/><strong>No local assessment history</strong><span>Completed assessments opened or created in this browser will appear here. Enter an ID to retrieve an existing report.</span></div>}<div className="history-disclaimer">The backend does not currently expose an assessment history list. This local list stores API assessment IDs and returned labels only.</div></Card>

      <div className="report-detail-column">
        {!selectedId && <Card className="report-placeholder"><div className="route-map-empty"><FileText size={26}/><strong>Select or retrieve an assessment</strong><span>Report values below are loaded directly from the saved assessment endpoint.</span></div></Card>}
        {selectedId && reportQuery.isPending && <Card className="report-placeholder"><div className="state-message">Loading saved route assessment…</div></Card>}
        {selectedId && reportQuery.isError && <div className="page-error" role="alert"><AlertTriangle size={16}/>{getApiErrorMessage(reportQuery.error)}<Button size="sm" onClick={() => void reportQuery.refetch()}>Retry</Button></div>}
        {report && <ReportDetail report={report} routeLines={routeLines}/>}
      </div>
    </div>
  </div>;
}

function ReportDetail({ report, routeLines }: { report: RouteAssessmentResponse; routeLines: Array<{ id: string; geometry: GeoJSON.Geometry }> }) {
  return <div className="report-dossier"><Card className="dossier-heading"><div><span className="dossier-kicker">SAVED ASSESSMENT · {report.assessment_id}</span><h2>{report.origin?.label ?? "Origin not resolved"} <span>to</span> {report.destination?.label ?? "Destination not resolved"}</h2><p>{titleCase(report.vehicle_profile)} · {report.report ? new Date(report.report.created_at).toLocaleString() : "Report timestamp unavailable"}</p></div><Badge tone={report.overall_status === "no_reported_hazards_found" ? "green" : report.overall_status === "reported_hazard_detected" ? "amber" : "red"}>{statusLabels[report.overall_status ?? "insufficient_information"]}</Badge></Card>
    {report.report && <Card className="dossier-summary"><div className="summary-icon"><ShieldCheck size={17}/></div><div><strong>{report.report.executive_summary}</strong><div className="summary-meta"><Badge tone={report.report.verification_verdict === "approved" ? "green" : report.report.verification_verdict === "approved_with_caveats" ? "amber" : "red"}>Verification: {titleCase(report.report.verification_verdict)}</Badge><span>Evidence completeness {(report.report.data_completeness_score * 100).toFixed(0)}%</span></div>{report.report.verification_warnings.map((warning, i) => <div className="dossier-warning" key={`${i}-${warning}`}><AlertTriangle size={12}/>{warning}</div>)}</div></Card>}
    {routeLines.length > 0 && <Card className="dossier-map-card"><div className="section-title"><Waypoints size={15}/>Returned candidate geometry</div><div className="dossier-map"><HazardMap incidents={[]} routeGeometries={routeLines}/></div></Card>}
    <Card className="dossier-routes"><div className="section-title"><Waypoints size={15}/>Route comparison <Badge>{report.candidates.length}</Badge></div>{report.candidates.length ? <div className="dossier-table-wrap"><table className="dossier-table"><thead><tr><th>RANK</th><th>ROUTE</th><th>DISTANCE</th><th>DURATION</th><th>RISK SCORE</th><th>STATUS</th></tr></thead><tbody>{[...report.candidates].sort((a,b) => a.rank_order-b.rank_order).map((route) => <tr key={route.id}><td>#{route.rank_order}</td><td>Alternative {route.route_index}</td><td>{(route.distance_meters / 1000).toFixed(2)} km</td><td>{duration(route.duration_seconds)}</td><td>{route.risk_score.toFixed(1)} / 100 · {titleCase(route.risk_level)}</td><td><Badge tone={route.assessment_status === "no_reported_hazards_found" ? "green" : route.assessment_status === "reported_hazard_detected" ? "amber" : "red"}>{statusLabels[route.assessment_status]}</Badge></td></tr>)}</tbody></table></div> : <p className="support-empty">This assessment contains no route candidates.</p>}
      {report.candidates.map((route) => <div className="dossier-route-explanation" key={route.id}><strong>Route {route.route_index} explanation</strong><p>{route.explanation_summary}</p><div className="dossier-hazards">{route.matched_hazards.length ? route.matched_hazards.map((hazard) => <div className="dossier-hazard" key={hazard.hazard_id}><span><b>{hazard.title}</b><small>{titleCase(hazard.hazard_type)} · {titleCase(hazard.severity)} · {hazard.distance_meters.toFixed(0)} m · {hazard.penalty_points.toFixed(1)} penalty points</small></span>{hazard.is_simulated && <Badge tone="amber">SIMULATED</Badge>}</div>) : <span className="support-empty">No hazard observations were associated with this route.</span>}</div></div>)}</Card>
    {report.report && <div className="dossier-evidence-grid"><Card className="dossier-evidence"><div className="section-title"><FileText size={14}/>Supporting RAG evidence <Badge>{report.report.rag_citations.length}</Badge></div>{report.report.rag_citations.length ? report.report.rag_citations.map((citation) => <article className="citation-item" key={citation.chunk_id}><div><strong>{citation.document_title}</strong><Badge>Page {citation.page_number}</Badge></div><span>{citation.filename} · relevance {(citation.relevance_score * 100).toFixed(0)}%</span><blockquote>{citation.quote}</blockquote><small>Chunk: {citation.chunk_id}</small></article>) : <p className="support-empty">Guidance could not be verified from RAG citations returned with this assessment.</p>}</Card><Card className="dossier-evidence"><div className="section-title"><Clock3 size={14}/>Report provenance</div><Info label="Assessment ID" value={report.assessment_id}/><Info label="Agent run" value={report.agent_run_id ?? "Not returned"}/><Info label="Verification verdict" value={report.report.verification_verdict}/><Info label="Created" value={new Date(report.report.created_at).toLocaleString()}/></Card></div>}
  </div>;
}
function duration(seconds: number) { const minutes = Math.round(seconds / 60); return minutes >= 60 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${minutes} min`; }
function Info({ label, value }: { label: string; value: string }) { return <div className="provenance-row"><span>{label}</span><strong>{value}</strong></div>; }
