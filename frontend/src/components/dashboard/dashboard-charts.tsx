import { useMemo } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HazardResponse, HazardType } from "../../types/backend";
import { titleCase } from "../../lib/format";

const categoryColors: Record<HazardType, string> = {
  flooding: "#4b9b8d",
  accident: "#56789a",
  road_blockage: "#c98b45",
  construction: "#a88a58",
  pothole_damage: "#9275a2",
  fallen_tree: "#699270",
  other: "#93a3a0",
};

export function IncidentTrendChart({ incidents }: { incidents: HazardResponse[] }) {
  const data = useMemo(() => {
    const today = new Date();
    const days = Array.from({ length: 7 }, (_, index) => {
      const day = new Date(today);
      day.setHours(0, 0, 0, 0);
      day.setDate(day.getDate() - (6 - index));
      return day;
    });
    const counts = new Map(days.map((day) => [day.toDateString(), 0]));
    for (const incident of incidents) {
      const created = new Date(incident.reported_at);
      if (!Number.isNaN(created.getTime()) && counts.has(created.toDateString())) {
        counts.set(created.toDateString(), (counts.get(created.toDateString()) ?? 0) + 1);
      }
    }
    return days.map((day) => ({
      day: new Intl.DateTimeFormat(undefined, { weekday: "short" }).format(day),
      reports: counts.get(day.toDateString()) ?? 0,
    }));
  }, [incidents]);

  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 8, right: 5, left: -24, bottom: 0 }}>
        <defs>
          <linearGradient id="incidentTrendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#4e9b8d" stopOpacity={0.19} />
            <stop offset="100%" stopColor="#4e9b8d" stopOpacity={0.015} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="#edf1f0" strokeDasharray="3 5" />
        <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: "#899795", fontSize: 11 }} dy={8} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: "#a1aeac", fontSize: 10 }} />
        <Tooltip
          cursor={{ stroke: "#b8d3ce", strokeDasharray: "3 3" }}
          contentStyle={{ border: "1px solid #e4ebea", borderRadius: 10, fontSize: 12, boxShadow: "0 8px 22px rgba(22,48,46,.08)" }}
          labelStyle={{ color: "#526462", fontWeight: 700 }}
        />
        <Area type="monotone" dataKey="reports" name="Reports" stroke="#3e8a7c" strokeWidth={2.5} fill="url(#incidentTrendFill)" activeDot={{ r: 4, strokeWidth: 2, stroke: "white" }} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function HazardMixChart({ incidents }: { incidents: HazardResponse[] }) {
  const data = useMemo(() => {
    const counts = new Map<HazardType, number>();
    for (const incident of incidents) {
      counts.set(incident.hazard_type, (counts.get(incident.hazard_type) ?? 0) + 1);
    }
    return [...counts.entries()]
      .map(([type, value]) => ({ name: titleCase(type), type, value, color: categoryColors[type] }))
      .sort((a, b) => b.value - a.value);
  }, [incidents]);
  const total = incidents.length;

  return (
    <div className="hazard-mix-layout">
      <div className="hazard-mix-chart">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius={51} outerRadius={71} paddingAngle={3} stroke="none">
              {data.map((entry) => <Cell key={entry.type} fill={entry.color} />)}
            </Pie>
            <Tooltip
              contentStyle={{ border: "1px solid #e4ebea", borderRadius: 10, fontSize: 12, boxShadow: "0 8px 22px rgba(22,48,46,.08)" }}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="hazard-mix-center">
          <strong>{total}</strong>
          <span>loaded</span>
        </div>
      </div>
      <div className="hazard-mix-legend">
        {data.length === 0 ? (
          <span className="text-xs text-[#98a5a3]">No incidents in this result.</span>
        ) : data.slice(0, 5).map((entry) => (
          <div key={entry.type} className="mix-legend-row">
            <span className="mix-legend-label"><i style={{ backgroundColor: entry.color }} />{entry.name}</span>
            <span className="mix-legend-value">{entry.value}</span>
          </div>
        ))}
        {data.length > 5 && <div className="mix-more-count">+{data.length - 5} other categories</div>}
      </div>
    </div>
  );
}
