import { useEffect, useState } from "react";

export interface LocalPreferences {
  displayName: string;
  workspaceRole: "Operations analyst" | "Dispatcher" | "Fleet operator";
  includeSimulatedByDefault: boolean;
}

const storageKey = "saferoute.frontend.preferences.v1";
const defaults: LocalPreferences = {
  displayName: "Operations desk",
  workspaceRole: "Operations analyst",
  includeSimulatedByDefault: true,
};

export function getPreferences(): LocalPreferences {
  if (typeof window === "undefined") return defaults;
  try {
    const raw = window.localStorage.getItem(storageKey);
    if (!raw) return defaults;
    const value = JSON.parse(raw) as Partial<LocalPreferences>;
    return {
      displayName: typeof value.displayName === "string" ? value.displayName : defaults.displayName,
      workspaceRole: value.workspaceRole === "Dispatcher" || value.workspaceRole === "Fleet operator" ? value.workspaceRole : "Operations analyst",
      includeSimulatedByDefault: typeof value.includeSimulatedByDefault === "boolean" ? value.includeSimulatedByDefault : defaults.includeSimulatedByDefault,
    };
  } catch {
    return defaults;
  }
}

export function savePreferences(value: LocalPreferences) {
  window.localStorage.setItem(storageKey, JSON.stringify(value));
  window.dispatchEvent(new CustomEvent("saferoute:preferences"));
}

export function usePreferences() {
  const [preferences, setPreferences] = useState(getPreferences);
  useEffect(() => {
    const refresh = () => setPreferences(getPreferences());
    window.addEventListener("saferoute:preferences", refresh);
    window.addEventListener("storage", refresh);
    return () => {
      window.removeEventListener("saferoute:preferences", refresh);
      window.removeEventListener("storage", refresh);
    };
  }, []);
  return preferences;
}
