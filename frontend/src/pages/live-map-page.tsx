import { useState } from "react";
import { AlertTriangle, Layers3, MapPin, RefreshCw, Search } from "lucide-react";
import { operationsApi } from "../api/operations";
import { HazardMap } from "../components/hazards/hazard-map";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { useIncident, useIncidents } from "../hooks/use-operations";
import { getApiErrorMessage } from "../api/client";
import { titleCase } from "../lib/format";
import type { HazardSeverity, HazardType, LifecycleStatus, VerificationStatus } from "../types/backend";
import { getPreferences } from "../lib/preferences";

export function LiveMapPage() {
  const [hazardType, setHazardType] = useState("");
  const [severity, setSeverity] = useState("");
  const [verification, setVerification] = useState("");
  const [lifecycle, setLifecycle] = useState<LifecycleStatus>("active");
  const [includeSimulated, setIncludeSimulated] = useState(() => getPreferences().includeSimulatedByDefault);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [assessmentId, setAssessmentId] = useState("");
  const [routeGeometries, setRouteGeometries] = useState<Array<{ id: string; geometry: GeoJSON.Geometry }>>([]);
  const [routeError, setRouteError] = useState("");
  const list = useIncidents({ hazard_type: (hazardType || undefined) as HazardType | undefined, severity: (severity || undefined) as HazardSeverity | undefined, verification_status: (verification || undefined) as VerificationStatus | undefined, lifecycle_status: lifecycle, include_simulated: includeSimulated, limit: 100, offset: 0 });
  const detail = useIncident(selectedId);
  const incidents = list.data?.items ?? [];

  async function loadRoute(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setRouteError("");
    try { const route = await operationsApi.getRouteAssessment(assessmentId.trim()); setRouteGeometries(route.candidates.map((candidate) => ({ id: candidate.id, geometry: candidate.geometry_geojson }))); }
    catch (error) { setRouteError(getApiErrorMessage(error)); setRouteGeometries([]); }
  }

  return <div className="hazard-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>GEOGRAPHICAL INTELLIGENCE</div><h1>Live hazard map</h1><p className="page-subtitle">Reported road hazards from the SafeRoute API, mapped at their returned coordinates.</p></div><Button size="sm" icon={<RefreshCw size={14}/>} onClick={() => void list.refetch()}>Refresh data</Button></div>
    <Card className="hazard-filter-bar">
      <Filter label="Hazard type" value={hazardType} onChange={setHazardType} values={["flooding","accident","road_blockage","construction","pothole_damage","fallen_tree","other"]}/>
      <Filter label="Severity" value={severity} onChange={setSeverity} values={["low","medium","high","critical"]}/>
      <Filter label="Verification" value={verification} onChange={setVerification} values={["unverified","verified","rejected","needs_clarification"]}/>
      <Filter label="Record status" value={lifecycle} onChange={(value) => setLifecycle(value as LifecycleStatus)} values={["active","resolved","expired"]}/>
      <label className="toggle-filter"><input type="checkbox" checked={includeSimulated} onChange={(event) => setIncludeSimulated(event.target.checked)}/>Include simulated</label>
      <span className="filter-count">{list.isPending ? "Loading…" : `${list.data?.total ?? 0} records`}</span>
    </Card>
    {list.isError && <div className="page-error" role="alert"><AlertTriangle size={17}/><span>{getApiErrorMessage(list.error)}</span><Button size="sm" onClick={() => void list.refetch()}>Retry</Button></div>}
    <div className="hazard-map-layout">
      <Card className="map-main-card"><div className="map-card-heading"><div><strong><MapPin size={15}/> Karachi incident footprint</strong><span>Marker color represents severity; dashed outlines identify simulated demonstration data.</span></div><Badge tone="teal">{incidents.length} LOADED</Badge></div>
        <div className="large-map-frame">{list.isPending ? <div className="state-message">Loading hazard coordinates…</div> : <HazardMap incidents={incidents} selectedId={selectedId} onSelect={(item) => setSelectedId(item.id)} routeGeometries={routeGeometries}/>}</div>
      </Card>
      <Card className="hazard-detail-card"><div className="section-title"><MapPin size={15}/>Selected incident</div>
        {!selectedId && <div className="state-message">Select a map marker to view incident details.</div>}
        {selectedId && detail.isPending && <div className="state-message">Loading incident details…</div>}
        {selectedId && detail.isError && <div className="page-error compact" role="alert">{getApiErrorMessage(detail.error)}<Button size="sm" onClick={() => void detail.refetch()}>Retry</Button></div>}
        {detail.data && <div className="detail-content"><h2>{detail.data.title}</h2><div className="badge-row"><Badge tone={detail.data.is_simulated ? "amber" : "neutral"}>{detail.data.is_simulated ? "SIMULATED" : titleCase(detail.data.verification_status)}</Badge><Badge tone={detail.data.severity === "critical" ? "red" : detail.data.severity === "high" ? "amber" : "blue"}>{titleCase(detail.data.severity)}</Badge></div><p>{detail.data.description}</p><Detail label="Type" value={titleCase(detail.data.hazard_type)}/><Detail label="Location" value={detail.data.address_text ?? detail.data.area_name ?? "Not provided"}/><Detail label="Passability" value={detail.data.passability ? titleCase(detail.data.passability) : "Unknown"}/><Detail label="Coordinates" value={`${detail.data.latitude.toFixed(5)}, ${detail.data.longitude.toFixed(5)}`}/><Detail label="Reported" value={new Date(detail.data.reported_at).toLocaleString()}/><Detail label="Lifecycle" value={titleCase(detail.data.lifecycle_status)}/></div>}
        <form onSubmit={loadRoute} className="route-overlay-form"><div className="section-title"><Layers3 size={15}/>Saved route GeoJSON</div><p>Load route geometries from an existing assessment ID.</p><label htmlFor="assessment-id">Assessment ID</label><div className="inline-search"><input id="assessment-id" value={assessmentId} onChange={(e) => setAssessmentId(e.target.value)} placeholder="Paste assessment ID" required/><Button size="sm" type="submit" icon={<Search size={13}/>}>Load</Button></div>{routeError && <p className="field-error" role="alert">{routeError}</p>}{routeGeometries.length > 0 && <p className="success-note">{routeGeometries.length} route geometry loaded from the API.</p>}</form>
      </Card>
    </div>
    {!list.isPending && !list.isError && incidents.length === 0 && <div className="empty-note">No incidents match these filters. Filters only show records returned by the backend.</div>}
    {list.data && list.data.total > incidents.length && <div className="data-note">Showing {incidents.length} of {list.data.total} matching records (API maximum page size: 100).</div>}
  </div>;
}

function Filter({ label, value, onChange, values }: { label: string; value: string; onChange: (value: string) => void; values: string[] }) { return <label className="filter-control">{label}<select value={value} onChange={(e) => onChange(e.target.value)}><option value="">All</option>{values.map((item) => <option value={item} key={item}>{titleCase(item)}</option>)}</select></label>; }
function Detail({ label, value }: { label: string; value: string }) { return <div className="detail-row"><span>{label}</span><strong>{value}</strong></div>; }
