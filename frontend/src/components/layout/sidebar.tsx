import { NavLink } from "react-router-dom";
import { ChevronRight, Settings2, ShieldCheck, X } from "lucide-react";
import { navigation } from "./navigation";
import { usePreferences } from "../../lib/preferences";

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const preferences = usePreferences();
  const initials = preferences.displayName.split(/\s+/).filter(Boolean).slice(0, 2).map((word) => word[0]?.toUpperCase()).join("") || "SR";
  return (
    <>
      {open && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={onClose} />}
      <aside className={`sidebar ${open ? "sidebar-open" : ""}`} aria-label="Primary navigation">
        <div className="sidebar-brand">
          <div className="brand-symbol" aria-hidden="true">
            <ShieldCheck size={20} strokeWidth={2.2} />
          </div>
          <div className="min-w-0">
            <div className="brand-wordmark">SafeRoute<span>AI</span></div>
            <div className="brand-caption">ROAD OPERATIONS</div>
          </div>
          <button className="sidebar-mobile-close" onClick={onClose} aria-label="Close navigation">
            <X size={18} />
          </button>
        </div>

        <div className="sidebar-section-label">WORKSPACE</div>
        <nav className="sidebar-nav">
          {navigation.slice(0, 2).map((item) => (
            <NavigationLink key={item.path} {...item} onNavigate={onClose} />
          ))}
        </nav>

        <div className="sidebar-section-label sidebar-section-spaced">OPERATIONS</div>
        <nav className="sidebar-nav">
          {navigation.slice(2, 9).map((item) => (
            <NavigationLink key={item.path} {...item} onNavigate={onClose} />
          ))}
        </nav>

        <div className="sidebar-spacer" />

        <NavLink
          to="/settings"
          onClick={onClose}
          className={({ isActive }) => `sidebar-link ${isActive ? "sidebar-link-active" : ""}`}
        >
          <Settings2 size={17} strokeWidth={1.8} />
          <span>Settings</span>
          <ChevronRight className="sidebar-link-chevron" size={14} />
        </NavLink>

        <div className="sidebar-region-card">
          <div className="region-card-top">
            <span className="region-dot" />
            <span>OPERATING REGION</span>
          </div>
          <div className="region-card-city">Karachi, Pakistan</div>
            <div className="region-card-note">Configured operating region</div>
        </div>

        <div className="sidebar-profile">
          <div className="profile-avatar">{initials}</div>
          <div className="min-w-0 flex-1">
            <div className="profile-name">{preferences.displayName}</div>
            <div className="profile-role">{preferences.workspaceRole} · local profile</div>
          </div>
          <span className="profile-presence" title="Workspace profile is not connected to an account" />
        </div>
      </aside>
    </>
  );
}

function NavigationLink({
  label,
  path,
  icon: Icon,
  onNavigate,
}: (typeof navigation)[number] & { onNavigate: () => void }) {
  return (
    <NavLink
      to={path}
      onClick={onNavigate}
      className={({ isActive }) => `sidebar-link ${isActive ? "sidebar-link-active" : ""}`}
    >
      <Icon size={17} strokeWidth={1.8} />
      <span>{label}</span>
    </NavLink>
  );
}
