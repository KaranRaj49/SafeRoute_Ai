import { useState } from "react";
import { AlertTriangle, CheckCircle2, CircleHelp, Database, Globe2, RefreshCw, Save, Settings2, UserRound } from "lucide-react";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { useBackendHealth } from "../hooks/use-operations";
import { getPreferences, savePreferences, usePreferences, type LocalPreferences } from "../lib/preferences";
import type { SubsystemStatus } from "../types/backend";

const roles: LocalPreferences["workspaceRole"][] = ["Operations analyst", "Dispatcher", "Fleet operator"];

export function SettingsPage() {
  const query = useBackendHealth();
  const saved = usePreferences();
  const [displayName, setDisplayName] = useState(saved.displayName);
  const [workspaceRole, setWorkspaceRole] = useState<LocalPreferences["workspaceRole"]>(saved.workspaceRole);
  const [includeSimulatedByDefault, setIncludeSimulatedByDefault] = useState(saved.includeSimulatedByDefault);
  const [savedMessage, setSavedMessage] = useState("");
  const health = query.data;
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const profile = { displayName: displayName.trim(), workspaceRole, includeSimulatedByDefault };
    if (!profile.displayName) return;
    savePreferences(profile);
    setSavedMessage("Preferences saved in this browser.");
  }

  function reset() {
    const defaults = { displayName: "Operations desk", workspaceRole: "Operations analyst" as const, includeSimulatedByDefault: true };
    savePreferences(defaults); setDisplayName(defaults.displayName); setWorkspaceRole(defaults.workspaceRole);
    setIncludeSimulatedByDefault(defaults.includeSimulatedByDefault); setSavedMessage("Default preferences restored.");
  }

  return <div className="settings-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>WORKSPACE CONFIGURATION</div><h1>Settings</h1><p className="page-subtitle">Manage local workspace preferences and inspect configuration information exposed by the backend.</p></div><Badge tone="neutral"><Settings2 size={12}/>LOCAL WORKSPACE</Badge></div>
    <div className="settings-grid"><div className="settings-main-column">
      <Card className="settings-card"><div className="settings-card-heading"><span className="knowledge-icon"><UserRound size={16}/></span><div><h2>Profile interface</h2><p>These display details are stored in this browser. The backend has no user profile endpoint.</p></div></div><form className="settings-form" onSubmit={submit}><label className="form-field">Display name<input value={displayName} maxLength={70} required onChange={(e) => { setDisplayName(e.target.value); setSavedMessage(""); }} placeholder="Operations desk"/></label><label className="form-field">Workspace role<select value={workspaceRole} onChange={(e) => { setWorkspaceRole(e.target.value as LocalPreferences["workspaceRole"]); setSavedMessage(""); }}>{roles.map((role) => <option key={role} value={role}>{role}</option>)}</select></label><div className="profile-preview"><div className="profile-preview-avatar">{displayName.trim().split(/\s+/).filter(Boolean).slice(0,2).map((word) => word[0]?.toUpperCase()).join("") || "SR"}</div><div><strong>{displayName || "Your display name"}</strong><span>{workspaceRole}</span></div><Badge>LOCAL PROFILE</Badge></div><div className="settings-actions"><Button type="submit" variant="primary" icon={<Save size={14}/>}>Save preferences</Button><Button type="button" variant="ghost" onClick={reset}>Restore defaults</Button>{savedMessage && <span className="settings-saved" role="status"><CheckCircle2 size={14}/>{savedMessage}</span>}</div></form></Card>
      <Card className="settings-card"><div className="settings-card-heading"><span className="knowledge-icon"><Globe2 size={16}/></span><div><h2>Operations display</h2><p>Choose whether simulated demonstration hazards are included by default in map and incident views.</p></div></div><label className="preference-toggle"><span><strong>Include simulated incidents by default</strong><small>Simulated records remain visibly labeled in the interface.</small></span><input type="checkbox" checked={includeSimulatedByDefault} onChange={(e) => { setIncludeSimulatedByDefault(e.target.checked); setSavedMessage(""); }}/></label><Button variant="primary" size="sm" icon={<Save size={13}/>} onClick={() => { savePreferences({ displayName: displayName.trim() || getPreferences().displayName, workspaceRole, includeSimulatedByDefault }); setSavedMessage("Preferences saved in this browser."); }}>Save display preference</Button></Card>
    </div>
    <div className="settings-side-column"><Card className="settings-card backend-config"><div className="settings-card-heading"><span className="knowledge-icon"><Database size={16}/></span><div><h2>Backend configuration</h2><p>Values reported by the SafeRoute health endpoint.</p></div><Button aria-label="Refresh backend status" size="sm" variant="ghost" icon={<RefreshCw size={14}/>} onClick={() => void query.refetch()} disabled={query.isFetching}/></div>
      {query.isPending && <div className="state-message">Loading backend configuration…</div>}{query.isError && <div className="page-error" role="alert"><AlertTriangle size={15}/><span>The backend configuration is unavailable.</span><Button size="sm" onClick={() => void query.refetch()}>Retry</Button></div>}
      {health && <><div className="config-row"><span>Application</span><strong>{health.app_name}</strong></div><div className="config-row"><span>Version</span><strong>{health.version}</strong></div><div className="config-row"><span>Environment</span><Badge tone={health.environment === "production" ? "amber" : "teal"}>{health.environment}</Badge></div><div className="config-row"><span>Overall API state</span><Badge tone={health.status === "ok" ? "green" : "amber"}>{health.status}</Badge></div><div className="subsystem-list"><div className="subsystem-list-heading">Reported subsystems</div>{Object.entries(health.subsystems).map(([name, subsystem]) => <Subsystem key={name} name={name} status={subsystem}/>)}</div></>}
      <div className="config-row frontend-config"><span>Frontend API base URL</span><strong>{apiBase}</strong></div><div className="config-note"><CircleHelp size={14}/><span>The API address is read from VITE_API_BASE_URL. Backend health does not expose secret values or arbitrary environment settings.</span></div>
    </Card></div></div>
  </div>;
}

function Subsystem({ name, status }: { name: string; status: SubsystemStatus }) { const tone = status.status === "ok" ? "green" : status.status === "unconfigured" ? "neutral" : "amber"; return <div className="subsystem-row"><span><i className={`subsystem-dot subsystem-${status.status}`}/>{titleCase(name)}</span><Badge tone={tone}>{titleCase(status.status)}</Badge>{status.detail && <small>{status.detail}</small>}</div>; }
function titleCase(value: string) { return value.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase()); }
