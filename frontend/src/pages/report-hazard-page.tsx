import { useState } from "react";
import { AlertTriangle, CheckCircle2, MapPin, Send } from "lucide-react";
import { Link } from "react-router-dom";
import { HazardMap } from "../components/hazards/hazard-map";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { useCreateIncident, useResumeIncident } from "../hooks/use-operations";
import { getApiErrorMessage } from "../api/client";
import type { HazardIntakeRequest, HazardSeverity, HazardType, LocationCandidate } from "../types/backend";

const hazardTypes: HazardType[] = ["flooding", "accident", "road_blockage", "construction", "pothole_damage", "fallen_tree", "other"];
const severities: HazardSeverity[] = ["low", "medium", "high", "critical"];

export function ReportHazardPage() {
  const create = useCreateIncident();
  const resume = useResumeIncident();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [type, setType] = useState<HazardType | "">("");
  const [severity, setSeverity] = useState<HazardSeverity | "">("");
  const [location, setLocation] = useState("");
  const [area, setArea] = useState("");
  const [latitude, setLatitude] = useState<number | null>(null);
  const [longitude, setLongitude] = useState<number | null>(null);
  const [affectedLanes, setAffectedLanes] = useState("");
  const [passability, setPassability] = useState<HazardIntakeRequest["passability"] | "">("");
  const result = resume.data ?? create.data;
  const interrupt = result?.interrupt;

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const payload: HazardIntakeRequest = {
      title: title.trim() || undefined,
      description: description.trim(),
      hazard_type: type || undefined,
      severity: severity || undefined,
      location_text: location.trim() || undefined,
      area_name: area.trim() || undefined,
      affected_lanes: affectedLanes.trim() || undefined,
      passability: passability || undefined,
      latitude: latitude ?? undefined,
      longitude: longitude ?? undefined,
      reporter_type: "driver",
      is_simulated: false,
    };
    create.mutate(payload);
  }

  function chooseCandidate(candidate: LocationCandidate) {
    if (result?.thread_id) resume.mutate({ threadId: result.thread_id, candidate });
  }

  const isPending = create.isPending || resume.isPending;
  const error = create.error ?? resume.error;

  return <div className="hazard-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>COMMUNITY INTAKE</div><h1>Report a hazard</h1><p className="page-subtitle">Share an observed road condition. Reports enter the hazard intake workflow for location verification.</p></div><Badge tone="teal">REAL REPORT</Badge></div>
    <div className="report-layout"><Card className="report-form-card"><form onSubmit={submit}>
      <div className="section-title">Incident details</div>
      <label className="form-field">Short title <span>Optional</span><input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Waterlogging near Nipa Chowrangi"/></label>
      <label className="form-field">What did you observe? <span className="required">Required</span><textarea value={description} minLength={5} maxLength={2000} required onChange={(e) => setDescription(e.target.value)} placeholder="Describe the hazard and its effect on the road…"/><small>{description.length}/2000 characters (minimum 5)</small></label>
      <div className="form-grid"><label className="form-field">Hazard type<select value={type} onChange={(e) => setType(e.target.value as HazardType | "")}><option value="">Let intake identify</option>{hazardTypes.map((v) => <option key={v} value={v}>{labelize(v)}</option>)}</select></label><label className="form-field">Severity<select value={severity} onChange={(e) => setSeverity(e.target.value as HazardSeverity | "")}><option value="">Let intake assess</option>{severities.map((v) => <option key={v} value={v}>{labelize(v)}</option>)}</select></label></div>
      <div className="form-grid"><label className="form-field">Location or landmark <input maxLength={300} value={location} onChange={(e) => setLocation(e.target.value)} placeholder="e.g. Nipa Chowrangi, Karachi"/></label><label className="form-field">Area name <input maxLength={120} value={area} onChange={(e) => setArea(e.target.value)} placeholder="e.g. Gulshan-e-Iqbal"/></label></div>
      <div className="form-grid"><label className="form-field">Affected lanes <input maxLength={80} value={affectedLanes} onChange={(e) => setAffectedLanes(e.target.value)} placeholder="If known"/></label><label className="form-field">Road passability<select value={passability} onChange={(e) => setPassability(e.target.value as HazardIntakeRequest["passability"])}><option value="">Unknown / not provided</option><option value="passable_with_caution">Passable with caution</option><option value="blocked_for_cars">Blocked for cars</option><option value="impassable">Impassable</option><option value="unknown">Unknown</option></select></label></div>
      <div className="coords-entry"><div><MapPin size={15}/><span>{latitude === null ? "No map point selected" : `Map point: ${latitude.toFixed(5)}, ${longitude?.toFixed(5)}`}</span></div>{latitude !== null && <Button size="sm" variant="ghost" onClick={() => { setLatitude(null); setLongitude(null); }}>Clear point</Button>}</div>
      <p className="form-hint">Provide a location name or choose a point on the map. If location matching is ambiguous, the workflow will ask you to confirm a suggested location.</p>
      <Button type="submit" variant="primary" disabled={isPending} icon={<Send size={15}/>}>{isPending ? "Submitting report…" : "Submit hazard report"}</Button>
    </form></Card>
    <div className="report-map-column"><Card className="report-map-card"><div className="map-card-heading"><div><strong>Pin the observed location</strong><span>Optional when a landmark or address is provided.</span></div></div><div className="report-map-frame"><HazardMap incidents={[]} onPick={(lat, lng) => { setLatitude(lat); setLongitude(lng); }}/></div></Card>
      <Card className="report-note"><AlertTriangle size={16}/><div><strong>Location verification</strong><p>Submitted coordinates and text are processed by the intake workflow. A report may pause for confirmation before it is recorded.</p></div></Card>
    </div></div>
    {error && <div className="page-error" role="alert"><AlertTriangle size={17}/>{getApiErrorMessage(error)}</div>}
    {result?.status === "waiting_human" && <Card className="intake-result waiting"><div className="result-icon"><MapPin size={18}/></div><div className="result-copy"><strong>Confirm the report location</strong><p>{interrupt?.prompt ?? "The workflow needs you to select a matching location."}</p>{interrupt?.candidates?.length ? <div className="candidate-list">{interrupt.candidates.map((candidate) => <Button key={`${candidate.lat}-${candidate.lng}`} variant="secondary" disabled={isPending} onClick={() => chooseCandidate(candidate)}>{candidate.label}<span>{Math.round(candidate.confidence * 100)}% match</span></Button>)}</div> : <p>No location candidates were supplied. Edit the report with a clearer location and submit again.</p>}</div></Card>}
    {result?.status === "completed" && <Card className="intake-result"><div className="result-icon"><CheckCircle2 size={18}/></div><div className="result-copy"><strong>Report intake completed</strong>{result.hazard ? <><p>{result.hazard.title} is now available in the incident register.</p><div className="badge-row"><Badge tone={result.hazard.is_simulated ? "amber" : "green"}>{result.hazard.is_simulated ? "SIMULATED" : "REPORTED"}</Badge><Badge>{labelize(result.hazard.verification_status)}</Badge></div><Link to="/incidents">Open incident management →</Link></> : <p>The workflow completed but did not return a persisted hazard record. Review the report details and try again if needed.</p>}</div></Card>}
    {result?.status === "failed" && <div className="page-error" role="alert">The intake workflow could not process this report. Please review the details and try again.</div>}
  </div>;
}

function labelize(value: string) { return value.split("_").map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" "); }
