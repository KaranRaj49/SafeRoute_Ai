import { useMemo, useState } from "react";
import { AlertTriangle, ClipboardList, Eye, RefreshCw, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { getApiErrorMessage } from "../api/client";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { useIncident, useIncidents } from "../hooks/use-operations";
import { formatRelativeTime, titleCase } from "../lib/format";
import type { HazardSeverity, HazardType, LifecycleStatus, VerificationStatus } from "../types/backend";
import { getPreferences } from "../lib/preferences";

export function IncidentsPage() {
  const [hazardType, setHazardType] = useState("");
  const [severity, setSeverity] = useState("");
  const [verification, setVerification] = useState("");
  const [lifecycle, setLifecycle] = useState<LifecycleStatus>("active");
  const [includeSimulated, setIncludeSimulated] = useState(() => getPreferences().includeSimulatedByDefault);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const list = useIncidents({ hazard_type: (hazardType || undefined) as HazardType | undefined, severity: (severity || undefined) as HazardSeverity | undefined, verification_status: (verification || undefined) as VerificationStatus | undefined, lifecycle_status: lifecycle, include_simulated: includeSimulated, limit: 100, offset: 0 });
  const detail = useIncident(selectedId);
  const filtered = useMemo(() => (list.data?.items ?? []).filter((item) => `${item.title} ${item.description} ${item.address_text ?? ""} ${item.area_name ?? ""}`.toLowerCase().includes(search.toLowerCase())), [list.data, search]);

  return <div className="hazard-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>OPERATIONS WORKSPACE</div><h1>Incident management</h1><p className="page-subtitle">Search and inspect hazard reports, including verification audit history returned by the API.</p></div><div className="heading-actions"><Link to="/report"><Button variant="primary">Report a hazard</Button></Link><Button size="sm" icon={<RefreshCw size={14}/>} onClick={() => void list.refetch()}>Refresh</Button></div></div>
    <div className="register-layout"><Card className="register-card"><div className="register-toolbar"><label className="search-box"><Search size={15}/><input aria-label="Search incidents" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search title, details, or location"/></label>
      <Filters hazardType={hazardType} setHazardType={setHazardType} severity={severity} setSeverity={setSeverity} verification={verification} setVerification={setVerification} lifecycle={lifecycle} setLifecycle={setLifecycle}/><label className="toggle-filter"><input type="checkbox" checked={includeSimulated} onChange={(e) => setIncludeSimulated(e.target.checked)}/>Include simulated</label></div>
      {list.isError && <div className="page-error" role="alert"><AlertTriangle size={16}/>{getApiErrorMessage(list.error)}<Button size="sm" onClick={() => void list.refetch()}>Retry</Button></div>}
      {list.isPending && <div className="state-message">Loading incident records…</div>}
      {!list.isPending && !list.isError && filtered.length === 0 && <div className="empty-register"><ClipboardList size={24}/><strong>No incidents found</strong><span>Try changing the filters or search terms.</span></div>}
      {filtered.length > 0 && <div className="table-scroll"><table className="management-table"><thead><tr><th>INCIDENT</th><th>TYPE</th><th>SEVERITY</th><th>STATUS</th><th>LOCATION</th><th>REPORTED</th><th/></tr></thead><tbody>{filtered.map((item) => <tr key={item.id} className={selectedId === item.id ? "selected-row" : ""}><td><strong>{item.title}</strong>{item.is_simulated && <Badge tone="amber">SIMULATED</Badge>}</td><td>{titleCase(item.hazard_type)}</td><td><Badge tone={item.severity === "critical" ? "red" : item.severity === "high" ? "amber" : item.severity === "medium" ? "blue" : "neutral"}>{titleCase(item.severity)}</Badge></td><td><Badge tone={item.verification_status === "verified" ? "green" : item.verification_status === "rejected" ? "red" : item.verification_status === "needs_clarification" ? "amber" : "neutral"}>{titleCase(item.verification_status)}</Badge><small>{titleCase(item.lifecycle_status)}</small></td><td>{item.address_text ?? item.area_name ?? "Location unavailable"}</td><td>{formatRelativeTime(item.reported_at)}</td><td><Button size="sm" variant="ghost" icon={<Eye size={14}/>} aria-label={`View ${item.title}`} onClick={() => setSelectedId(item.id)}>View</Button></td></tr>)}</tbody></table></div>}
      <div className="register-footer">Showing {filtered.length} matching loaded records{list.data ? ` · ${list.data.total} returned by API` : ""}{list.data && list.data.total > list.data.items.length ? " · first 100 records" : ""}</div>
    </Card>
    <Card className="management-detail"><div className="section-title"><Eye size={15}/>Incident details</div>{!selectedId && <div className="state-message">Choose an incident to inspect its details and audit events.</div>}{selectedId && detail.isPending && <div className="state-message">Loading details…</div>}{selectedId && detail.isError && <div className="page-error compact" role="alert">{getApiErrorMessage(detail.error)}<Button size="sm" onClick={() => void detail.refetch()}>Retry</Button></div>}{detail.data && <div className="detail-content"><h2>{detail.data.title}</h2><div className="badge-row"><Badge tone={detail.data.is_simulated ? "amber" : "neutral"}>{detail.data.is_simulated ? "SIMULATED DATA" : "REPORTED DATA"}</Badge><Badge>{titleCase(detail.data.verification_status)}</Badge><Badge>{titleCase(detail.data.lifecycle_status)}</Badge></div><p>{detail.data.description}</p><Detail label="Hazard type" value={titleCase(detail.data.hazard_type)}/><Detail label="Severity" value={titleCase(detail.data.severity)}/><Detail label="Location" value={detail.data.address_text ?? detail.data.area_name ?? "Not provided"}/><Detail label="Coordinates" value={`${detail.data.latitude.toFixed(5)}, ${detail.data.longitude.toFixed(5)}`}/><Detail label="Passability" value={detail.data.passability ? titleCase(detail.data.passability) : "Unknown"}/><Detail label="Confidence" value={`${Math.round(detail.data.confidence_score * 100)}%`}/><div className="audit-section"><strong>Verification history</strong>{detail.data.verification_events.length ? detail.data.verification_events.map((event) => <div className="audit-event" key={event.id}><div><b>{titleCase(event.previous_status)} → {titleCase(event.new_status)}</b><span>{event.actor} · {new Date(event.created_at).toLocaleString()}</span></div>{event.rationale && <p>{event.rationale}</p>}</div>) : <p>No verification events have been recorded for this incident.</p>}</div></div>}</Card></div>
    <div className="api-capability-note"><AlertTriangle size={15}/><span>Review and detail are available from the current API. Verification, rejection, resolution, and reopen actions are not exposed by the running API contract, so this page does not offer mutation controls.</span></div>
  </div>;
}

function Filters(props: { hazardType: string; setHazardType: (value: string) => void; severity: string; setSeverity: (value: string) => void; verification: string; setVerification: (value: string) => void; lifecycle: string; setLifecycle: (value: LifecycleStatus) => void }) {
  return <div className="register-filters"><Filter label="Type" value={props.hazardType} onChange={props.setHazardType} values={["flooding","accident","road_blockage","construction","pothole_damage","fallen_tree","other"]}/><Filter label="Severity" value={props.severity} onChange={props.setSeverity} values={["low","medium","high","critical"]}/><Filter label="Verification" value={props.verification} onChange={props.setVerification} values={["unverified","verified","rejected","needs_clarification"]}/><Filter label="Status" value={props.lifecycle} onChange={(v) => props.setLifecycle(v as LifecycleStatus)} values={["active","resolved","expired"]}/></div>;
}
function Filter({ label, value, onChange, values }: { label: string; value: string; onChange: (value: string) => void; values: string[] }) { return <label className="mini-filter">{label}<select value={value} onChange={(e) => onChange(e.target.value)}><option value="">All</option>{values.map((v) => <option key={v} value={v}>{titleCase(v)}</option>)}</select></label>; }
function Detail({ label, value }: { label: string; value: string }) { return <div className="detail-row"><span>{label}</span><strong>{value}</strong></div>; }
