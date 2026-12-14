import { useState } from "react";
import { Bell, ChevronDown, Menu, RefreshCw } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { pageLabels } from "./navigation";
import { useBackendHealth } from "../../hooks/use-operations";
import { operationsKeys } from "../../hooks/use-operations";
import { Button } from "../ui/button";
import { usePreferences } from "../../lib/preferences";

interface AppHeaderProps {
  onMenuClick: () => void;
}

export function AppHeader({ onMenuClick }: AppHeaderProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: health, isError, isFetching } = useBackendHealth();
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const preferences = usePreferences();
  const workspaceInitials = preferences.displayName.split(/\s+/).filter(Boolean).slice(0, 2).map((word) => word[0]?.toUpperCase()).join("") || "SR";
  const label = pageLabels.get(location.pathname) ?? "Operations";

  async function refreshWorkspace() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: operationsKeys.incidents }),
      queryClient.invalidateQueries({ queryKey: operationsKeys.agentRuns }),
      queryClient.invalidateQueries({ queryKey: operationsKeys.health }),
    ]);
  }

  const healthTone = isError || health?.status === "degraded" ? "header-status-warn" : "header-status-ok";
  const healthLabel = isError ? "API unavailable" : health?.status === "degraded" ? "API degraded" : "API responding";

  return (
    <header className="app-header">
      <div className="header-left">
        <button className="mobile-menu-button" onClick={onMenuClick} aria-label="Open navigation">
          <Menu size={20} />
        </button>
        <div className="breadcrumb-row">
          <button className="breadcrumb-root" onClick={() => navigate("/dashboard")}>SafeRoute AI</button>
          <span className="breadcrumb-separator">/</span>
          <span className="breadcrumb-current">{label}</span>
        </div>
      </div>

      <div className="header-actions">
        <div className={`header-health ${healthTone}`} title={health?.subsystems?.database?.detail ?? undefined}>
          <span className="header-health-dot" />
          <span>{healthLabel}</span>
        </div>
        <div className="header-action-wrap">
          <Button
            variant="ghost"
            size="sm"
            className="header-icon-button"
            aria-label="Notifications"
            aria-expanded={notificationsOpen}
            onClick={() => setNotificationsOpen((open) => !open)}
            icon={<Bell size={17} strokeWidth={1.8} />}
          />
          {notificationsOpen && (
            <div className="notification-popover" role="status">
              <div className="popover-title">Notifications</div>
              <p>Notifications are not provided by the current backend API.</p>
              <button onClick={() => setNotificationsOpen(false)}>Dismiss</button>
            </div>
          )}
        </div>
        <span className="header-divider" />
        <button className="header-workspace" onClick={() => navigate("/settings")}>
          <span className="workspace-avatar">{workspaceInitials}</span>
          <span className="workspace-label">{preferences.displayName}</span>
          <ChevronDown size={14} className="workspace-chevron" />
        </button>
        <Button
          size="sm"
          variant="secondary"
          className="header-refresh"
          disabled={isFetching}
          onClick={refreshWorkspace}
          icon={<RefreshCw size={14} className={isFetching ? "animate-spin" : ""} />}
        >
          {isFetching ? "Refreshing" : "Refresh"}
        </Button>
      </div>
    </header>
  );
}
