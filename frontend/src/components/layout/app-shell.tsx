import { useState } from "react";
import { Outlet } from "react-router-dom";
import { AppHeader } from "./app-header";
import { Sidebar } from "./sidebar";

export function AppShell() {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <div className="app-frame">
      <Sidebar open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />
      <div className="app-main">
        <AppHeader onMenuClick={() => setMobileNavOpen(true)} />
        <main id="main-content" className="app-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
