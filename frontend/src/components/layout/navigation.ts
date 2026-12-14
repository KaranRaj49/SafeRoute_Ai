import {
  Activity,
  BookOpenText,
  FileChartColumnIncreasing,
  LayoutDashboard,
  MapPinned,
  Route,
  Settings2,
  ShieldAlert,
  Siren,
  UsersRound,
  type LucideIcon,
} from "lucide-react";

export interface NavigationItem {
  label: string;
  path: string;
  icon: LucideIcon;
  phase: 1 | 2 | 3 | 4;
}

export const navigation: NavigationItem[] = [
  { label: "Overview", path: "/overview", icon: LayoutDashboard, phase: 1 },
  { label: "Operations dashboard", path: "/dashboard", icon: Activity, phase: 1 },
  { label: "Live hazard map", path: "/map", icon: MapPinned, phase: 2 },
  { label: "Report a hazard", path: "/report", icon: Siren, phase: 2 },
  { label: "Route intelligence", path: "/routes", icon: Route, phase: 3 },
  { label: "Agent command center", path: "/agents", icon: UsersRound, phase: 3 },
  { label: "Knowledge center", path: "/knowledge", icon: BookOpenText, phase: 4 },
  { label: "Incident management", path: "/incidents", icon: ShieldAlert, phase: 2 },
  { label: "Route reports", path: "/reports", icon: FileChartColumnIncreasing, phase: 4 },
  { label: "Settings", path: "/settings", icon: Settings2, phase: 4 },
];

export const pageLabels = new Map(navigation.map(({ path, label }) => [path, label]));
