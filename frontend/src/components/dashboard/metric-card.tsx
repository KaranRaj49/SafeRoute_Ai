import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Card } from "../ui/card";

interface MetricCardProps {
  label: string;
  value: string | number;
  detail: string;
  icon: LucideIcon;
  tone: "teal" | "green" | "amber" | "navy";
  suffix?: ReactNode;
}

const iconTone = {
  teal: "metric-icon-teal",
  green: "metric-icon-green",
  amber: "metric-icon-amber",
  navy: "metric-icon-navy",
};

export function MetricCard({ label, value, detail, icon: Icon, tone, suffix }: MetricCardProps) {
  return (
    <Card className="metric-card">
      <div className="metric-card-top">
        <span className="metric-label">{label}</span>
        <span className={`metric-icon ${iconTone[tone]}`}><Icon size={17} strokeWidth={1.8} /></span>
      </div>
      <div className="metric-value-row">
        <span className="metric-value">{value}</span>
        {suffix}
      </div>
      <div className="metric-detail">{detail}</div>
    </Card>
  );
}
