"""Agent 6: Verification Agent — audits completeness, caveats, and safety claims."""

import re
from typing import Any, Literal

from app.graph.state import VerificationOutput

PROHIBITED_CLAIM_PATTERNS = (
    re.compile(r"\bcompletely\s+safe\b", re.IGNORECASE),
    re.compile(r"\b100%\s+safe\b", re.IGNORECASE),
    re.compile(r"\bguaranteed\s+safe\b", re.IGNORECASE),
    re.compile(r"\bno\s+hazards\s+exist\s+anywhere\b", re.IGNORECASE),
    re.compile(r"\blive\s+traffic\s+confirms\b", re.IGNORECASE),
)

SAFE_REPLACEMENT = "no reported hazards found in available data"


def sanitize_safety_claims(text: str) -> tuple[str, int]:
    """Replace prohibited absolute safety claims and count violations caught."""
    caught = 0
    cleaned = text
    for pattern in PROHIBITED_CLAIM_PATTERNS:
        matches = pattern.findall(cleaned)
        if matches:
            caught += len(matches)
            cleaned = pattern.sub(SAFE_REPLACEMENT, cleaned)
    return cleaned, caught


class VerificationAgent:
    """Specialist Agent 6: Final evidence completeness and safety-guardrail gatekeeper."""

    def verify_hazard_intake(
        self,
        *,
        detected_hazard: dict[str, Any] | None,
        verified_locations: dict[str, Any] | None,
        out_of_bounds_warning: bool,
    ) -> VerificationOutput:
        warnings: list[str] = []
        completeness = 0.0

        if detected_hazard:
            completeness += 0.50
            missing = detected_hazard.get("missing_fields", [])
            if missing:
                warnings.append(f"Report missing optional details: {', '.join(missing)}.")
        if verified_locations and "hazard" in verified_locations:
            completeness += 0.50
        if out_of_bounds_warning:
            warnings.append("Reported coordinates lie outside the Karachi operational bounding box.")

        if completeness < 1.0:
            return VerificationOutput(
                verdict="blocked_insufficient_data",
                data_completeness_score=completeness,
                warnings=warnings or ["Hazard classification or location verification incomplete."],
                prohibited_claims_caught=0,
                executive_summary="Hazard intake requires additional details before persistence.",
            )

        verdict: Literal["approved", "approved_with_caveats"] = (
            "approved_with_caveats" if warnings else "approved"
        )
        return VerificationOutput(
            verdict=verdict,
            data_completeness_score=completeness,
            warnings=warnings,
            prohibited_claims_caught=0,
            executive_summary=(
                f"Hazard '{detected_hazard.get('title', 'Report')}' validated at "
                f"({verified_locations['hazard']['lat']:.4f}, "
                f"{verified_locations['hazard']['lng']:.4f}) as unverified pending operator review."
                if detected_hazard and verified_locations
                else "Hazard validated."
            ),
        )

    def verify_route_assessment(
        self,
        *,
        verified_locations: dict[str, Any] | None,
        scored_routes: list[dict[str, Any]],
        rag_guidance: dict[str, Any] | None,
        routing_error: str | None,
        snap_warnings: list[str],
        out_of_bounds_warning: bool,
    ) -> VerificationOutput:
        warnings: list[str] = list(snap_warnings)
        completeness = 0.0
        claims_caught = 0

        if verified_locations and "origin" in verified_locations and "destination" in verified_locations:
            completeness += 0.25
        else:
            warnings.append("Origin or destination coordinates could not be verified.")

        if scored_routes and not routing_error:
            completeness += 0.25
            # DB hazard check executed alongside scoring
            completeness += 0.25
        else:
            warnings.append(routing_error or "Candidate routes could not be retrieved from OSRM.")

        if rag_guidance and rag_guidance.get("rag_sufficient"):
            completeness += 0.25
        else:
            warnings.append(
                "Road safety guidance could not be verified from the uploaded Knowledge Base."
            )

        if out_of_bounds_warning:
            warnings.append("One or more endpoints lie outside the Karachi operational bounds.")

        has_simulated = False
        has_unverified = False
        for route in scored_routes:
            cleaned, count = sanitize_safety_claims(str(route.get("explanation_summary", "")))
            route["explanation_summary"] = cleaned
            claims_caught += count
            for mh in route.get("matched_hazards", []):
                if mh.get("is_simulated"):
                    has_simulated = True
                if mh.get("verification_status") == "unverified":
                    has_unverified = True

        if has_simulated:
            warnings.append("Assessment includes simulated Karachi demonstration hazard data.")
        if has_unverified:
            warnings.append("One or more matched hazards are unverified and require operator review.")
        warnings.append("Live traffic conditions and unreported road closures are not monitored.")

        if claims_caught > 0:
            warnings.append(
                f"Verification guardrail sanitized {claims_caught} prohibited safety claim(s)."
            )

        if not scored_routes or routing_error:
            return VerificationOutput(
                verdict="blocked_insufficient_data",
                data_completeness_score=round(completeness, 2),
                warnings=warnings,
                prohibited_claims_caught=claims_caught,
                executive_summary=(
                    "Insufficient information: route assessment could not be completed because "
                    "candidate routes were unavailable."
                ),
            )

        top = scored_routes[0]
        raw_exec = (
            f"Candidate Route #{top['route_index'] + 1} is ranked #1 "
            f"({top['distance_meters'] / 1000:.2f} km, risk score {top['risk_score']:.1f}/100, "
            f"status: {top['assessment_status']}). {top['explanation_summary']}"
        )
        sanitized_exec, exec_caught = sanitize_safety_claims(raw_exec)
        claims_caught += exec_caught

        verdict: Literal["approved", "approved_with_caveats"] = (
            "approved_with_caveats" if warnings else "approved"
        )
        return VerificationOutput(
            verdict=verdict,
            data_completeness_score=round(completeness, 2),
            warnings=warnings,
            prohibited_claims_caught=claims_caught,
            executive_summary=sanitized_exec,
        )

