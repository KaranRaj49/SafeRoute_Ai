import { ArrowLeft, ArrowUpRight, CircleDashed } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { navigation } from "../components/layout/navigation";
import { Card } from "../components/ui/card";

const phaseNames: Record<number, string> = {
  1: "Foundation",
  2: "Incidents & maps",
  3: "Routes & agents",
  4: "Knowledge & reports",
};

export function PlaceholderPage() {
  const { pathname } = useLocation();
  const page = navigation.find((item) => item.path === pathname);
  if (!page) return null;
  const Icon = page.icon;

  return (
    <div className="placeholder-page">
      <div className="eyebrow"><span className="eyebrow-mark" />SAFEROUTE AI WORKSPACE</div>
      <h1>{page.label}</h1>
      <p className="page-subtitle">This section is staged for a later frontend phase.</p>
      <Card className="phase-card">
        <div className="phase-card-icon"><Icon size={23} /></div>
        <div className="phase-card-copy">
          <div className="phase-overline">PHASE {page.phase} · {phaseNames[page.phase]}</div>
          <h2>{page.label} is not connected yet</h2>
          <p>Phase 1 delivers the application shell and live operations dashboard. This page will be built against the backend’s actual API contracts in its planned phase.</p>
          <Link to="/dashboard" className="phase-back-link"><ArrowLeft size={15} />Return to operations dashboard</Link>
        </div>
        <div className="phase-status"><CircleDashed size={15} />Planned <ArrowUpRight size={14} /></div>
      </Card>
    </div>
  );
}
