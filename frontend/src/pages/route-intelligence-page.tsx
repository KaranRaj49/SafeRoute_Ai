import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, ArrowDownUp, Clock3, FileText, MapPin, Route as RouteIcon, Search, ShieldCheck, Waypoints } from "lucide-react";
import { operationsApi } from "../api/operations";
import { HazardMap } from "../components/hazards/hazard-map";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { getApiErrorMessage } from "../api/client";
import { useAnalyzeRoute, useResumeRoute } from "../hooks/use-operations";
import type { LocationCandidate, RouteAssessmentResponse, VehicleProfile } from "../types/backend";
import { rememberAssessment } from "../lib/assessment-history";

const vehicleOptions: VehicleProfile[] = ["passenger_car", "ambulance", "heavy_truck", "motorcycle"];
const assessmentLabels: Record<string, string> = {
  reported_hazard_detected: "Reported hazard detected",
  no_reported_hazards_found: "No reported hazards found in available data",
  insufficient_information: "Insufficient information",
  requires_human_verification: "Route requires human verification",
};

export function RouteIntelligencePage() {
  const analyze = useAnalyzeRoute();
  const resume = useResumeRoute();
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [vehicle, setVehicle] = useState<VehicleProfile>("passenger_car");
  const [savedId, setSavedId] = useState("");
  const [savedError, setSavedError] = useState("");
  const [loadedAssessment, setLoadedAssessment] = useState<RouteAssessmentResponse | null>(null);
  const result: RouteAssessmentResponse | undefined = resume.data ?? analyze.data;
  const isPending = analyze.isPending || resume.isPending;
  const error = analyze.error ?? resume.error;
  const candidates = result?.candidates ?? [];

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoadedAssessment(null);
    analyze.reset();
    resume.reset();
    analyze.mutate({ origin_text: origin.trim(), destination_text: destination.trim(), vehicle_profile: vehicle });
  }
  function chooseCandidate(field: "origin" | "destination", candidate: LocationCandidate) {
    if (result?.thread_id) resume.mutate({ threadId: result.thread_id, field, candidate });
  }
  async function loadAssessment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSavedError("");
    setLoadedAssessment(null);
    analyze.reset();
    resume.reset();
    try { const saved = await operationsApi.getRouteAssessment(savedId.trim()); setLoadedAssessment(saved); }
    catch (loadError) { setSavedError(getApiErrorMessage(loadError)); }
  }
  const current = loadedAssessment ?? result;
  useEffect(() => {
    if (current?.status === "completed") rememberAssessment(current);
  }, [current]);

  return <div className="route-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>ROUTE ASSESSMENT</div><h1>Route intelligence</h1><p className="page-subtitle">Compare OSRM alternatives against reported hazards and the verified guidance available to this system.</p></div><Badge tone="teal"><Waypoints size={12}/> API assessed</Badge></div>
    <div className="route-workspace"><Card className="route-request-card"><div className="section-title"><MapPin size={15}/>Journey request</div><form onSubmit={submit} className="route-request-form"><label className="form-field">Origin <span className="required">Required</span><input minLength={2} maxLength={300} required value={origin} onChange={(e) => setOrigin(e.target.value)} placeholder="e.g. Gulshan-e-Iqbal, Karachi"/></label><div className="journey-connector"><i/></div><label className="form-field">Destination <span className="required">Required</span><input minLength={2} maxLength={300} required value={destination} onChange={(e) => setDestination(e.target.value)} placeholder="e.g. Shahrah-e-Faisal, Karachi"/></label><label className="form-field">Vehicle profile<select value={vehicle} onChange={(e) => setVehicle(e.target.value as VehicleProfile)}>{vehicleOptions.map((v) => <option key={v} value={v}>{label(v)}</option>)}</select></label><Button type="submit" variant="primary" disabled={isPending} icon={<RouteIcon size={15}/>}>{isPending ? "Assessing routes…" : "Analyse alternatives"}</Button><p className="route-disclaimer">Route calculation and risk scoring depend on configured OSRM and hazard services. This system does not monitor live traffic or unreported closures.</p></form>
      <form className="saved-assessment-form" onSubmit={loadAssessment}><div className="section-title"><Search size={14}/>Open saved assessment</div><p>Retrieve a previously saved assessment by its API ID.</p><div className="inline-search"><input value={savedId} onChange={(e) => setSavedId(e.target.value)} required placeholder="Assessment UUID"/><Button size="sm" type="submit">Load</Button></div>{savedError && <div className="field-error">{savedError}</div>}</form></Card>
      <Card className="route-map-card"><div className="map-card-heading"><div><strong><Waypoints size={15}/>Candidate route geometries</strong><span>Line data returned by the route assessment API.</span></div>{current && <Badge tone="teal">{current.candidates.length} ROUTES</Badge>}</div><div className="route-map-frame">{current && current.candidates.length ? <HazardMap incidents={[]} routeGeometries={current.candidates.map((c) => ({ id: c.id, geometry: c.geometry_geojson }))}/> : <div className="route-map-empty"><Waypoints size={26}/><strong>{current?.status === "completed" ? "No route geometry returned" : "Route alternatives will appear here"}</strong><span>{current?.status === "completed" ? "The backend returned no candidate geometries for this assessment." : "Enter both endpoints to request OSRM route geometries."}</span></div>}</div></Card>
    </div>
    {error && <div className="page-error" role="alert"><AlertTriangle size={16}/>{getApiErrorMessage(error)}<Button size="sm" onClick={() => analyze.reset()}>Dismiss</Button></div>}
    {current?.status === "waiting_human" && <Card className="route-interrupt"><div className="result-icon"><MapPin size={17}/></div><div><strong>Confirm {current.interrupt?.field ?? "route"} location</strong><p>{current.interrupt?.prompt ?? "The location verification step needs clarification."}</p><div className="candidate-list">{(current.interrupt?.candidates ?? []).map((candidate) => <Button key={`${candidate.lat},${candidate.lng}`} variant="secondary" disabled={isPending} onClick={() => chooseCandidate(current.interrupt?.field ?? "origin", candidate)}>{candidate.label}<span>{Math.round(candidate.confidence * 100)}% match</span></Button>)}</div></div></Card>}
    {current?.status === "failed" && <div className="page-error" role="alert">The route workflow failed. No alternative route or score is shown unless the backend returns it.</div>}
      {current?.status === "completed" && current.candidates.length === 0 && <div className="empty-note">No candidate routes were returned. The assessment report below contains the backend verification status and any available explanation.</div>}
    {current?.status === "completed" && <>
      <div className="route-result-heading"><div><h2>Assessment results</h2><p>{current.origin?.label ?? "Origin not resolved"} <ArrowDownUp size={12}/> {current.destination?.label ?? "Destination not resolved"} · {label(current.vehicle_profile)}</p></div><Badge tone={current.overall_status === "no_reported_hazards_found" ? "green" : current.overall_status === "reported_hazard_detected" ? "amber" : "red"}>{assessmentLabels[current.overall_status ?? "insufficient_information"]}</Badge></div>
      {current.report && <Card className="assessment-summary"><div className="summary-icon"><ShieldCheck size={17}/></div><div><strong>{current.report.executive_summary}</strong><div className="summary-meta"><Badge tone={current.report.verification_verdict === "approved" ? "green" : current.report.verification_verdict === "approved_with_caveats" ? "amber" : "red"}>Verification: {label(current.report.verification_verdict)}</Badge><span>Evidence completeness {Math.round(current.report.data_completeness_score * 100)}%</span></div>{current.report.verification_warnings.length > 0 && <ul className="warning-list">{current.report.verification_warnings.map((warning, i) => <li key={`${i}-${warning}`}>{warning}</li>)}</ul>}</div></Card>}
      <div className="route-candidate-grid">{candidates.slice().sort((a,b) => a.rank_order-b.rank_order).map((candidate) => <Card className={`route-candidate ${candidate.rank_order === 1 ? "route-ranked-first" : ""}`} key={candidate.id}><div className="candidate-header"><div><span className="candidate-kicker">RANK {candidate.rank_order} · ROUTE {candidate.route_index}</span><h3>{candidate.rank_order === 1 ? "Highest ranked alternative" : `Alternative ${candidate.route_index}`}</h3></div><Badge tone={candidate.assessment_status === "no_reported_hazards_found" ? "green" : candidate.assessment_status === "reported_hazard_detected" ? "amber" : "red"}>{assessmentLabels[candidate.assessment_status]}</Badge></div><div className="route-metrics"><Metric icon={<RouteIcon size={14}/>} label="Distance" value={formatDistance(candidate.distance_meters)}/><Metric icon={<Clock3 size={14}/>} label="Estimated duration" value={formatDuration(candidate.duration_seconds)}/><Metric icon={<ShieldCheck size={14}/>} label="Risk score" value={Number.isFinite(candidate.risk_score) ? `${candidate.risk_score.toFixed(1)} / 100` : "Not returned"}/></div><div className="risk-level-row"><span>Risk level</span><strong>{label(candidate.risk_level)}</strong><span>Composite cost: {candidate.composite_cost.toFixed(1)}</span></div><p className="route-explanation">{candidate.explanation_summary || "No explanation was returned for this candidate."}</p><div className="hazard-evidence"><strong>Nearby reported hazards <Badge>{candidate.matched_hazards.length}</Badge></strong>{candidate.matched_hazards.length ? candidate.matched_hazards.map((h) => <div className="matched-hazard" key={h.hazard_id}><span className="hazard-evidence-dot"/><div><b>{h.title}</b><span>{label(h.hazard_type)} · {label(h.severity)} · {h.distance_meters.toFixed(0)} m from route · {h.penalty_points.toFixed(1)} penalty points</span>{(h.is_simulated || h.verification_status !== "verified") && <Badge tone="amber">{h.is_simulated ? "SIMULATED" : label(h.verification_status)}</Badge>}</div></div>) : <p>No hazards were matched to this route in the returned assessment data.</p>}</div></Card>)}</div>
      {current.report && <div className="route-support-grid"><Card className="support-card"><div className="section-title"><FileText size={15}/>Verified knowledge evidence</div>{current.report.rag_citations.length ? current.report.rag_citations.map((citation) => <article className="citation-item" key={citation.chunk_id}><div><strong>{citation.document_title}</strong><Badge>Page {citation.page_number}</Badge></div><span>{citation.filename} · relevance {(citation.relevance_score * 100).toFixed(0)}%</span><blockquote>{citation.quote}</blockquote><small>Chunk: {citation.chunk_id}</small></article>) : <p className="support-empty">The backend returned no qualifying RAG citations for this assessment. Guidance could not be verified from the available evidence.</p>}{current.report.safety_recommendations.length > 0 && <div className="recommendations"><strong>Backend recommendations</strong><ul>{current.report.safety_recommendations.map((item, i) => <li key={`${i}-${item}`}>{item}</li>)}</ul></div>}</Card><Card className="support-card"><div className="section-title"><ShieldCheck size={15}/>Assessment provenance</div><Info label="Assessment ID" value={current.assessment_id}/><Info label="Agent run ID" value={current.agent_run_id ?? "Not returned"}/><Info label="Verification verdict" value={label(current.report.verification_verdict)}/><Info label="Report created" value={new Date(current.report.created_at).toLocaleString()}/><p className="route-disclaimer">Scores, ranks, distances, and route geometry are displayed from deterministic backend assessment fields.</p></Card></div>}
    </>}
  </div>;
}

function label(value: string) { return value.split("_").map((part) => part.charAt(0).toUpperCase()+part.slice(1)).join(" "); }
function formatDistance(meters: number) { return meters >= 1000 ? `${(meters/1000).toFixed(2)} km` : `${meters.toFixed(0)} m`; }
function formatDuration(seconds: number) { const total = Math.round(seconds/60); return total >= 60 ? `${Math.floor(total/60)} h ${total%60} min` : `${total} min`; }
function Metric({ icon, label: name, value }: { icon: React.ReactNode; label: string; value: string }) { return <div className="route-metric">{icon}<span>{name}</span><strong>{value}</strong></div>; }
function Info({ label: name, value }: { label: string; value: string }) { return <div className="provenance-row"><span>{name}</span><strong>{value}</strong></div>; }
