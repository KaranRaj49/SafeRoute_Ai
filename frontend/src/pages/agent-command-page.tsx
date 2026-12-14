import { useMemo, useState } from "react";
import { Activity, AlertTriangle, Bot, CheckCircle2, Clock3, GitBranch, LoaderCircle, ShieldCheck, Sparkles } from "lucide-react";
import { getApiErrorMessage } from "../api/client";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { useAgentRunDetail, useAgentRuns } from "../hooks/use-operations";
import { formatRelativeTime, titleCase } from "../lib/format";
import type { AgentStepLog, WorkflowRunStatus } from "../types/backend";

const agentNames: Record<string, string> = {
  supervisor_node: "LangGraph Supervisor",
  hazard_detection_node: "Hazard Detection Agent",
  location_verification_node: "Location Verification Agent",
  rag_knowledge_node: "RAG Road Knowledge Agent",
  route_planning_node: "Route Planning Agent",
  risk_assessment_node: "Risk Assessment Agent",
  verification_node: "Verification Agent",
  human_clarification_node: "Human clarification",
};

export function AgentCommandPage() {
  const runs = useAgentRuns();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = selectedId ?? runs.data?.[0]?.id ?? null;
  const activeRun = runs.data?.find((run) => run.id === selected);
  const detail = useAgentRunDetail(selected, activeRun?.status === "running" || activeRun?.status === "waiting_human");
  const steps = useMemo(() => [...(detail.data?.steps ?? [])].sort((a,b) => a.step_order-b.step_order), [detail.data?.steps]);
  const ragSteps = steps.filter((step) => step.node_name === "rag_knowledge_node");
  const verificationSteps = steps.filter((step) => step.node_name === "verification_node");

  return <div className="agents-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>LANGGRAPH OBSERVABILITY</div><h1>Agent command center</h1><p className="page-subtitle">Inspect persisted workflow runs, specialist traces, RAG retrieval summaries, and verification outputs.</p></div><Button size="sm" icon={<Activity size={14}/>} onClick={() => void runs.refetch()}>Refresh runs</Button></div>
    {runs.isError && <div className="page-error" role="alert"><AlertTriangle size={16}/>{getApiErrorMessage(runs.error)}<Button size="sm" onClick={() => void runs.refetch()}>Retry</Button></div>}
    <div className="agents-layout"><Card className="runs-register"><div className="section-title"><Activity size={15}/>Workflow runs <Badge>{runs.data?.length ?? 0}</Badge></div>{runs.isPending && <div className="state-message">Loading workflow runs…</div>}{!runs.isPending && runs.data?.length === 0 && <div className="runs-empty"><div className="runs-empty-icon"><Bot size={19}/></div><strong>No workflow runs returned</strong><span>Runs will appear here after a hazard intake or route assessment has been submitted.</span></div>}{runs.data?.map((run) => <button type="button" key={run.id} className={`run-select-row ${run.id === selected ? "run-select-active" : ""}`} onClick={() => setSelectedId(run.id)}><span className={`run-status-node run-${run.status}`}><RunIcon status={run.status}/></span><span className="run-select-main"><strong>{titleCase(run.workflow_mode.replace("_", " "))}</strong><small>{titleCase(run.status)} · {formatRelativeTime(run.started_at)}</small></span><code>{run.id.slice(0,8)}</code></button>)}<div className="runs-register-footer">Auto-refreshes every 10 seconds. Active run details refresh every 5 seconds.</div></Card>
      <div className="agent-detail-column">
        {detail.isError && <div className="page-error" role="alert"><AlertTriangle size={16}/>{getApiErrorMessage(detail.error)}<Button size="sm" onClick={() => void detail.refetch()}>Retry</Button></div>}
        {detail.isPending && <Card className="agent-empty-detail"><div className="state-message">Loading persisted run trace…</div></Card>}
        {!selected && !runs.isPending && <Card className="agent-empty-detail"><div className="route-map-empty"><Bot size={27}/><strong>Select a workflow run</strong><span>Only activity returned by the backend is shown.</span></div></Card>}
        {detail.data && <>
          <Card className="workflow-status-card"><div className="workflow-status-icon"><GitBranch size={17}/></div><div className="workflow-status-copy"><div><span>Supervisor managed workflow</span><Badge tone={tone(detail.data.status)}>{titleCase(detail.data.status)}</Badge></div><strong>{titleCase(detail.data.workflow_mode.replace("_", " "))}</strong><small>Run {detail.data.id} · thread {detail.data.thread_id}</small></div><div className="workflow-time"><Clock3 size={13}/>{formatRelativeTime(detail.data.started_at)}</div></Card>
          {detail.data.status === "waiting_human" && <div className="api-capability-note"><AlertTriangle size={15}/><span>This workflow is waiting for human input. Continue it from the report or route page using its clarification prompt.</span></div>}
          {detail.data.error_message && <div className="page-error" role="alert"><AlertTriangle size={16}/>{detail.data.error_message}</div>}
          <Card className="timeline-card"><div className="timeline-heading"><div><span className="panel-eyebrow">PERSISTED EXECUTION TRACE</span><h2>Workflow timeline</h2></div><Badge>{steps.length} logged steps</Badge></div>{steps.length ? <div className="agent-timeline">{steps.map((step) => <TraceStep step={step} key={step.id}/>)}</div> : <div className="state-message">No specialist steps have been persisted for this run.</div>}</Card>
          <div className="agent-evidence-grid"><EvidenceCard icon={<Sparkles size={15}/>} title="RAG retrieval activity" steps={ragSteps} empty="No RAG retrieval trace was returned for this workflow."/><EvidenceCard icon={<ShieldCheck size={15}/>} title="Verification output" steps={verificationSteps} empty="No verification trace was returned for this workflow."/></div>
          <Card className="final-state-card"><div className="section-title"><CheckCircle2 size={15}/>Persisted final state summary</div>{detail.data.final_state_summary_json ? <pre>{JSON.stringify(detail.data.final_state_summary_json, null, 2)}</pre> : <p>No final state summary has been returned yet.</p>}</Card>
        </>}
      </div>
    </div>
  </div>;
}

function TraceStep({ step }: { step: AgentStepLog }) {
  const [expanded, setExpanded] = useState(false);
  return <article className="timeline-step"><div className={`timeline-node timeline-${step.status}`}><RunIcon status={step.status as WorkflowRunStatus}/></div><div className="timeline-step-body"><button type="button" className="timeline-step-toggle" onClick={() => setExpanded((value) => !value)}><span className="timeline-step-main"><strong>{agentNames[step.node_name] ?? titleTitle(step.node_name)}</strong><small>{step.node_name} · step {step.step_order}{step.execution_group ? ` · ${step.execution_group}` : ""}</small></span><span className="timeline-step-meta"><Badge tone={tone(step.status)}>{titleCase(step.status)}</Badge>{step.duration_ms !== null && <small>{step.duration_ms} ms</small>}</span></button>{step.error_message && <div className="trace-error"><AlertTriangle size={13}/>{step.error_message}</div>}{expanded && <div className="trace-payload-grid"><Payload title="Input summary" value={step.input_summary_json}/><Payload title="Output summary" value={step.output_summary_json}/></div>}</div></article>;
}
function EvidenceCard({ icon, title, steps, empty }: { icon: React.ReactNode; title: string; steps: AgentStepLog[]; empty: string }) { return <Card className="agent-evidence-card"><div className="section-title">{icon}{title}<Badge>{steps.length}</Badge></div>{steps.length ? steps.map((step) => <div key={step.id} className="evidence-entry"><div><strong>{agentNames[step.node_name] ?? step.node_name}</strong><Badge tone={tone(step.status)}>{titleCase(step.status)}</Badge></div><Payload title="Retrieval / verification result" value={step.output_summary_json}/></div>) : <p className="support-empty">{empty}</p>}</Card>; }
function Payload({ title, value }: { title: string; value: Record<string, unknown> }) { return <div className="trace-payload"><strong>{title}</strong><pre>{Object.keys(value).length ? JSON.stringify(value, null, 2) : "No summary fields returned."}</pre></div>; }
function RunIcon({ status }: { status: WorkflowRunStatus }) { if (status === "completed") return <CheckCircle2 size={14}/>; if (status === "failed") return <AlertTriangle size={14}/>; if (status === "waiting_human") return <AlertTriangle size={14}/>; return <LoaderCircle size={14} className="spin-icon"/>; }
function tone(status: string): "neutral" | "teal" | "green" | "amber" | "red" { if (status === "completed" || status === "success") return "green"; if (status === "failed" || status === "error") return "red"; if (status === "waiting_human") return "amber"; if (status === "running") return "teal"; return "neutral"; }
function titleTitle(value: string) { return titleCase(value.replace(/_/g, " ")); }
