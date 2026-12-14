import type { RouteAssessmentResponse } from "../types/backend";

export interface AssessmentHistoryEntry {
  assessment_id: string;
  origin_label: string;
  destination_label: string;
  vehicle_profile: string;
  overall_status: string | null;
  created_at: string;
}

const historyKey = "saferoute.route-assessment-history.v1";

export function readAssessmentHistory(): AssessmentHistoryEntry[] {
  try {
    const value: unknown = JSON.parse(window.localStorage.getItem(historyKey) ?? "[]");
    if (!Array.isArray(value)) return [];
    return value.filter((entry): entry is AssessmentHistoryEntry => Boolean(
      entry && typeof entry === "object" && typeof entry.assessment_id === "string" && typeof entry.created_at === "string",
    ));
  } catch { return []; }
}

export function rememberAssessment(assessment: RouteAssessmentResponse) {
  if (assessment.status !== "completed" || !assessment.report) return;
  const entry: AssessmentHistoryEntry = {
    assessment_id: assessment.assessment_id,
    origin_label: assessment.origin?.label ?? "Origin not resolved",
    destination_label: assessment.destination?.label ?? "Destination not resolved",
    vehicle_profile: assessment.vehicle_profile,
    overall_status: assessment.overall_status,
    created_at: assessment.report.created_at,
  };
  const entries = [entry, ...readAssessmentHistory().filter((item) => item.assessment_id !== entry.assessment_id)].slice(0, 50);
  window.localStorage.setItem(historyKey, JSON.stringify(entries));
  window.dispatchEvent(new CustomEvent("saferoute:assessment-history"));
}
