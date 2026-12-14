import {
  Activity,
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  CircleDot,
  Clock3,
  FileCheck2,
  MapPin,
  Route,
  ShieldAlert,
  Signal,
  Siren,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useActiveIncidents, useBackendHealth, useRecentAgentRuns } from "../hooks/use-operations";
import { formatRelativeTime, titleCase } from "../lib/format";
import type { AgentRunSummary, HazardResponse, WorkflowRunStatus } from "../types/backend";
import { MetricCard } from "../components/dashboard/metric-card";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";

const IncidentMap = lazy(() =>
  import("../components/dashboard/incident-map").then((module) => ({ default: module.IncidentMap })),
);
const IncidentTrendChart = lazy(() =>
  import("../components/dashboard/dashboard-charts").then((module) => ({ default: module.IncidentTrendChart })),
);
const HazardMixChart = lazy(() =>
  import("../components/dashboard/dashboard-charts").then((module) => ({ default: module.HazardMixChart })),
);

export function DashboardPage() {
  const incidentsQuery = useActiveIncidents();
  const runsQuery = useRecentAgentRuns();
  const healthQuery = useBackendHealth();
  const incidents = incidentsQuery.data?.items ?? [];
  const runs = runsQuery.data ?? [];

  const verifiedCount = incidents.filter((item) => item.verification_status === "verified").length;
  const reviewCount = incidents.filter((item) => ["unverified", "needs_clarification"].includes(item.verification_status)).length;
  const highPriorityCount = incidents.filter((item) => ["high", "critical"].includes(item.severity)).length;
  const reviewRatio = incidents.length ? Math.round((verifiedCount / incidents.length) * 100) : 0;
  const historyLimited = incidentsQuery.data ? incidentsQuery.data.total > incidents.length : false;

  const currentDate = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
  }).format(new Date());

  return (
    <div className="dashboard-page">
      <div className="page-heading dashboard-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-mark" />OPERATIONS CENTER <span className="eyebrow-divider">/</span> KARACHI</div>
          <h1>Operations dashboard</h1>
          <p className="page-subtitle">A live view of reported road conditions and workflow activity.</p>
        </div>
        <div className="dashboard-heading-right">
          <div className="current-date"><Clock3 size={14} />{currentDate}</div>
          <div className="dashboard-status"><span className="dashboard-status-dot" />{healthQuery.data?.status === "degraded" ? "Backend degraded" : healthQuery.isError ? "Backend unavailable" : "Operational view"}</div>
        </div>
      </div>

      <section className="metric-grid" aria-label="Incident and workflow summary">
        <MetricCard
          label="Active incidents"
          value={incidentsQuery.isPending ? "—" : incidentsQuery.isError ? "Unavailable" : (incidentsQuery.data?.total ?? 0).toLocaleString()}
          detail="Current active records in the API"
          icon={Siren}
          tone="teal"
          suffix={<span className="metric-trend metric-trend-neutral"><CircleDot size={12} />REPORTED</span>}
        />
        <MetricCard
          label="Verified · loaded page"
          value={incidentsQuery.isPending ? "—" : incidentsQuery.isError ? "Unavailable" : verifiedCount.toLocaleString()}
          detail={incidents.length ? `Of ${incidents.length} active records returned` : "No active incident records returned"}
          icon={CheckCircle2}
          tone="green"
          suffix={incidents.length > 0 && <span className="metric-trend metric-trend-positive"><ArrowUpRight size={13} />{reviewRatio}%</span>}
        />
        <MetricCard
          label="Awaiting review · loaded page"
          value={incidentsQuery.isPending ? "—" : incidentsQuery.isError ? "Unavailable" : reviewCount.toLocaleString()}
          detail={incidents.length ? "Unverified or needs clarification" : "No review queue records returned"}
          icon={ShieldAlert}
          tone="amber"
          suffix={highPriorityCount > 0 && <span className="metric-trend metric-trend-warning"><AlertTriangle size={12} />{highPriorityCount} PRIORITY</span>}
        />
        <MetricCard
          label="Recent agent runs"
          value={runsQuery.isPending ? "—" : runsQuery.isError ? "Unavailable" : runs.length.toLocaleString()}
          detail="Latest runs returned by the API"
          icon={Activity}
          tone="navy"
          suffix={<span className="metric-trend metric-trend-neutral">LATEST</span>}
        />
      </section>

      {(incidentsQuery.isError || runsQuery.isError || healthQuery.isError) && (
        <div className="connection-alert" role="alert">
          <AlertTriangle size={17} />
          <div>
            <strong>Some live data could not be loaded.</strong>
            <span>{incidentsQuery.error && incidentsQuery.error instanceof Error ? incidentsQuery.error.message : "Check the API connection and try refreshing."}</span>
          </div>
          <Button size="sm" variant="secondary" onClick={() => void Promise.all([incidentsQuery.refetch(), runsQuery.refetch(), healthQuery.refetch()])}>Retry</Button>
        </div>
      )}

      <div className="dashboard-main-grid">
        <Card className="dashboard-panel trend-panel">
          <PanelHeading
            icon={Activity}
            eyebrow="REPORTING PULSE"
            title="Incident activity"
            trailing={<Badge tone="teal">7 DAYS</Badge>}
          />
          <div className="trend-chart-area">
            {incidentsQuery.isError ? <InlineError /> : <Suspense fallback={<ChartLoading />}><IncidentTrendChart incidents={incidents} /></Suspense>}
          </div>
          <div className="chart-footnote">Daily reports from the active incidents returned by the backend. No historical summary endpoint is available.</div>
        </Card>

        <Card className="dashboard-panel mix-panel">
          <PanelHeading
            icon={ShieldAlert}
            eyebrow="CURRENT REGISTER"
            title="Hazard categories"
            trailing={<Badge tone="neutral">{incidents.length} LOADED</Badge>}
          />
          <div className="mix-chart-area">
            {incidentsQuery.isError ? <InlineError /> : <Suspense fallback={<ChartLoading />}><HazardMixChart incidents={incidents} /></Suspense>}
          </div>
          <div className="chart-footnote">Category mix for the loaded active incident page.</div>
        </Card>
      </div>

      <div className="dashboard-secondary-grid">
        <Card className="dashboard-panel map-panel">
          <PanelHeading
            icon={MapPin}
            eyebrow="GEOGRAPHICAL ACTIVITY"
            title="Karachi incident footprint"
            trailing={<Badge tone="neutral">{incidents.length} RECORDS</Badge>}
          />
          <Suspense fallback={<div className="incident-map-frame map-loading">Loading map…</div>}><IncidentMap incidents={incidents} /></Suspense>
          <div className="map-panel-footer">
            <span><i className="footer-dot footer-dot-teal" />{incidents.length} active records loaded</span>
            <span className="map-footer-caption">Markers use coordinates returned by the API</span>
          </div>
        </Card>

        <Card className="dashboard-panel runs-panel">
          <PanelHeading
            icon={Activity}
            eyebrow="LANGGRAPH WORKFLOWS"
            title="Recent agent activity"
            trailing={<Link className="text-link" to="/agents">View center <ArrowRight size={13} /></Link>}
          />
          <AgentActivityList runs={runs} loading={runsQuery.isPending} failed={runsQuery.isError} />
          <div className="runs-panel-footer">
            <span>Showing up to 8 latest workflow runs</span>
            <Signal size={14} />
          </div>
        </Card>
      </div>

      <Card className="dashboard-panel incidents-panel">
        <PanelHeading
          icon={FileCheck2}
          eyebrow="INCIDENT REGISTER"
          title="Latest reported incidents"
          trailing={<Link className="text-link" to="/incidents">Open register <ArrowRight size={13} /></Link>}
        />
        <IncidentTable incidents={incidents.slice(0, 6)} loading={incidentsQuery.isPending} failed={incidentsQuery.isError} />
        <div className="incidents-panel-footer">
          <span>{historyLimited ? `Showing 6 of ${incidentsQuery.data?.total.toLocaleString()} total active records; charts and map use up to 100.` : `Showing ${Math.min(6, incidents.length)} of ${incidentsQuery.data?.total ?? 0} active records.`}</span>
          <span className="incidents-footer-note"><Route size={13} /> Route assessment history is not exposed by the current API.</span>
        </div>
      </Card>
    </div>
  );
}

function PanelHeading({
  icon: Icon,
  eyebrow,
  title,
  trailing,
}: {
  icon: LucideIcon;
  eyebrow: string;
  title: string;
  trailing?: React.ReactNode;
}) {
  return (
    <div className="panel-heading">
      <div className="panel-heading-main">
        <div className="panel-icon"><Icon size={16} strokeWidth={1.8} /></div>
        <div>
          <div className="panel-eyebrow">{eyebrow}</div>
          <h2>{title}</h2>
        </div>
      </div>
      {trailing && <div className="panel-trailing">{trailing}</div>}
    </div>
  );
}

function IncidentTable({
  incidents,
  loading,
  failed,
}: {
  incidents: HazardResponse[];
  loading: boolean;
  failed: boolean;
}) {
  if (failed) return <InlineError />;
  if (loading) return <div className="table-state">Loading incident records…</div>;
  if (!incidents.length) return <div className="table-state">No active incidents were returned by the backend.</div>;

  return (
    <div className="table-scroll">
      <table className="incident-table">
        <thead>
          <tr><th>INCIDENT</th><th>TYPE</th><th>SEVERITY</th><th>VERIFICATION</th><th>LOCATION</th><th>REPORTED</th></tr>
        </thead>
        <tbody>
          {incidents.map((incident) => (
            <tr key={incident.id}>
              <td>
                <div className="incident-name-cell">
                  <span className={`incident-type-mark mark-${incident.hazard_type}`} />
                  <span className="incident-name-text">
                    <strong>{incident.title}</strong>
                    {incident.is_simulated && <span className="simulated-inline">SIMULATED</span>}
                  </span>
                </div>
              </td>
              <td><span className="table-secondary-text">{titleCase(incident.hazard_type)}</span></td>
              <td><SeverityBadge severity={incident.severity} /></td>
              <td><VerificationBadge status={incident.verification_status} /></td>
              <td><span className="location-cell"><MapPin size={13} />{incident.address_text ?? incident.area_name ?? "Location unavailable"}</span></td>
              <td><span className="time-cell">{formatRelativeTime(incident.reported_at)}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AgentActivityList({
  runs,
  loading,
  failed,
}: {
  runs: AgentRunSummary[];
  loading: boolean;
  failed: boolean;
}) {
  if (failed) return <div className="runs-state"><InlineError /></div>;
  if (loading) return <div className="runs-state">Loading workflow activity…</div>;
  if (!runs.length) {
    return (
      <div className="runs-empty">
        <div className="runs-empty-icon"><Activity size={19} /></div>
        <strong>No agent runs returned</strong>
        <span>Workflow activity will appear here after a report or route analysis is submitted.</span>
      </div>
    );
  }

  return (
    <div className="agent-run-list">
      {runs.slice(0, 5).map((run) => (
        <div className="agent-run-row" key={run.id}>
          <span className={`run-status-node run-${run.status}`}><RunStatusIcon status={run.status} /></span>
          <div className="agent-run-content">
            <div className="agent-run-title">{run.workflow_mode === "hazard_intake" ? "Hazard intake" : "Route assessment"}</div>
            <div className="agent-run-subtitle"><span className={`run-status-text run-text-${run.status}`}>{titleCase(run.status)}</span><span className="run-separator">·</span>{formatRelativeTime(run.started_at)}</div>
          </div>
          <span className="agent-run-id">{run.id.slice(0, 8)}</span>
        </div>
      ))}
    </div>
  );
}

function RunStatusIcon({ status }: { status: WorkflowRunStatus }) {
  if (status === "completed") return <CheckCircle2 size={14} />;
  if (status === "failed") return <AlertTriangle size={13} />;
  if (status === "waiting_human") return <AlertTriangle size={13} />;
  return <CircleDot size={13} />;
}

function SeverityBadge({ severity }: { severity: HazardResponse["severity"] }) {
  const tone = severity === "critical" ? "red" : severity === "high" ? "amber" : severity === "medium" ? "blue" : "neutral";
  return <Badge tone={tone}>{titleCase(severity)}</Badge>;
}

function VerificationBadge({ status }: { status: HazardResponse["verification_status"] }) {
  const tone = status === "verified" ? "green" : status === "rejected" ? "red" : status === "needs_clarification" ? "amber" : "neutral";
  return <Badge tone={tone}>{titleCase(status)}</Badge>;
}

function InlineError() {
  return <div className="inline-error"><AlertTriangle size={15} />Live records are unavailable.</div>;
}
import { Suspense, lazy } from "react";

function ChartLoading() {
  return <div className="chart-loading">Loading visualization…</div>;
}
