"""Deterministic spatial risk engine using pyproj UTM Zone 42N + Shapely 2.x."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point

from app.schemas.common import AssessmentStatus, RiskLevel, VehicleProfile
from app.services.routing.base import OsrmRouteCandidate

# WGS84 -> UTM Zone 42N (Karachi, Pakistan) for exact meter distances.
_TO_UTM42N = Transformer.from_crs("EPSG:4326", "EPSG:32642", always_xy=True)


def _to_utm42n(geom: LineString | Point) -> LineString | Point:
    def _transform_coords(coords: np.ndarray) -> np.ndarray:
        x_t, y_t = _TO_UTM42N.transform(coords[:, 0], coords[:, 1])
        return np.column_stack((x_t, y_t))

    return shapely.transform(geom, _transform_coords)

MAX_AFFECTING_DISTANCE_METERS = 250.0

SEVERITY_BASE: dict[str, float] = {
    "low": 10.0,
    "medium": 25.0,
    "high": 45.0,
    "critical": 70.0,
}

VERIFICATION_WEIGHT: dict[str, float] = {
    "verified": 1.00,
    "unverified": 0.65,
    "needs_clarification": 0.50,
}

HAZARD_TYPE_WEIGHT: dict[str, float] = {
    "flooding": 1.15,
    "road_blockage": 1.15,
    "accident": 1.10,
    "fallen_tree": 1.05,
    "construction": 0.95,
    "pothole_damage": 0.85,
    "other": 0.90,
}


@dataclass(frozen=True)
class ActiveHazardRecord:
    """Lightweight immutable snapshot of an active hazard for deterministic scoring."""

    id: UUID
    title: str
    hazard_type: str
    severity: str
    verification_status: str
    latitude: float
    longitude: float
    passability: str | None
    is_simulated: bool
    reported_at: datetime


@dataclass(frozen=True)
class ScoredCandidateResult:
    """Immutable deterministic spatial assessment for one candidate route."""

    route_index: int
    rank_order: int
    distance_meters: float
    duration_seconds: float
    composite_cost: float
    geometry_geojson: dict[str, Any]
    risk_score: float
    risk_level: RiskLevel
    assessment_status: AssessmentStatus
    matched_hazards: list[dict[str, Any]]
    nearby_incident_count: int
    deterministic_summary: str


def _proximity_band(distance_meters: float) -> str:
    if distance_meters <= 50.0:
        return "direct_intersection"
    if distance_meters <= 150.0:
        return "near_corridor"
    if distance_meters <= MAX_AFFECTING_DISTANCE_METERS:
        return "approach_buffer"
    return "outside_corridor"


def _distance_weight(distance_meters: float) -> float:
    if distance_meters <= 50.0:
        return 1.00
    if distance_meters <= 150.0:
        return 0.60
    if distance_meters <= MAX_AFFECTING_DISTANCE_METERS:
        return 0.25
    return 0.00


def _recency_weight(reported_at: datetime, now: datetime) -> float:
    ts = reported_at if reported_at.tzinfo is not None else reported_at.replace(tzinfo=UTC)
    age_hours = max(0.0, (now - ts).total_seconds() / 3600.0)
    if age_hours <= 6.0:
        return 1.00
    if age_hours <= 24.0:
        return 0.85
    if age_hours <= 72.0:
        return 0.60
    return 0.35


def _profile_multiplier(hazard_type: str, profile: VehicleProfile) -> float:
    if hazard_type == "flooding":
        return {
            VehicleProfile.MOTORCYCLE: 1.30,
            VehicleProfile.PASSENGER_CAR: 1.20,
            VehicleProfile.AMBULANCE: 1.25,
            VehicleProfile.HEAVY_TRUCK: 0.85,
        }[profile]
    if hazard_type in {"road_blockage", "fallen_tree"}:
        return {
            VehicleProfile.HEAVY_TRUCK: 1.25,
            VehicleProfile.AMBULANCE: 1.20,
            VehicleProfile.PASSENGER_CAR: 1.10,
            VehicleProfile.MOTORCYCLE: 0.90,
        }[profile]
    return 1.00


def _classify_risk_level(score: float) -> RiskLevel:
    if score <= 0.0:
        return RiskLevel.LOW
    if score < 30.0:
        return RiskLevel.MODERATE
    if score < 60.0:
        return RiskLevel.HIGH
    return RiskLevel.CRITICAL


class SpatialRiskEngine:
    """Deterministic Shapely/pyproj hazard-to-route intersection and scoring engine."""

    @staticmethod
    def evaluate_routes(
        *,
        candidates: list[OsrmRouteCandidate],
        hazards: list[ActiveHazardRecord],
        vehicle_profile: VehicleProfile,
        now: datetime | None = None,
    ) -> list[ScoredCandidateResult]:
        eval_time = now or datetime.now(UTC)

        # Pre-project active hazards to UTM Zone 42N once
        projected_hazards = [
            (h, _to_utm42n(Point(h.longitude, h.latitude)))
            for h in hazards
        ]

        preliminary: list[ScoredCandidateResult] = []
        for candidate in candidates:
            coords = candidate.geometry_geojson.get("coordinates", [])
            if len(coords) < 2:
                continue

            route_line_wgs84 = LineString(coords)
            route_line_utm = _to_utm42n(route_line_wgs84)

            total_penalty = 0.0
            impassable_direct_hit = False
            has_unverified_critical = False
            matched: list[dict[str, Any]] = []

            for hazard, hazard_pt_utm in projected_hazards:
                dist_m = float(route_line_utm.distance(hazard_pt_utm))
                w_dist = _distance_weight(dist_m)
                if w_dist == 0.0:
                    continue

                base = SEVERITY_BASE.get(hazard.severity, 25.0)
                w_type = HAZARD_TYPE_WEIGHT.get(hazard.hazard_type, 1.00)
                w_ver = VERIFICATION_WEIGHT.get(hazard.verification_status, 0.50)
                w_rec = _recency_weight(hazard.reported_at, eval_time)
                w_prof = _profile_multiplier(hazard.hazard_type, vehicle_profile)
                penalty = round(base * w_type * w_dist * w_ver * w_rec * w_prof, 2)
                total_penalty += penalty

                intersects_route = dist_m <= 50.0
                if intersects_route and hazard.passability == "impassable":
                    impassable_direct_hit = True
                if hazard.severity == "critical" and hazard.verification_status == "unverified":
                    has_unverified_critical = True

                matched.append(
                    {
                        "hazard_id": str(hazard.id),
                        "title": hazard.title,
                        "hazard_type": hazard.hazard_type,
                        "severity": hazard.severity,
                        "verification_status": hazard.verification_status,
                        "passability": hazard.passability,
                        "is_simulated": hazard.is_simulated,
                        "distance_meters": round(dist_m, 1),
                        "proximity_band": _proximity_band(dist_m),
                        "intersects_route": intersects_route,
                        "penalty_points": penalty,
                    }
                )

            if impassable_direct_hit and total_penalty < 60.0:
                total_penalty = 60.0

            risk_score = round(min(100.0, total_penalty), 2)
            risk_level = _classify_risk_level(risk_score)

            if not matched:
                status = AssessmentStatus.NO_REPORTED_HAZARDS_FOUND
                summary = (
                    f"No reported hazards found along this "
                    f"{candidate.distance_meters / 1000:.2f} km corridor in available data."
                )
            elif has_unverified_critical:
                status = AssessmentStatus.REQUIRES_HUMAN_VERIFICATION
                summary = (
                    f"Route requires human verification: {len(matched)} reported hazard(s) "
                    f"detected including unverified critical incident(s)."
                )
            else:
                status = AssessmentStatus.REPORTED_HAZARD_DETECTED
                summary = (
                    f"Reported hazard detected: {len(matched)} incident(s) within 250m "
                    f"(risk score {risk_score:.1f}/100)."
                )

            composite_cost = round(
                candidate.duration_seconds * (1.0 + risk_score / 35.0),
                2,
            )

            matched_sorted = sorted(matched, key=lambda m: m["distance_meters"])
            preliminary.append(
                ScoredCandidateResult(
                    route_index=candidate.route_index,
                    rank_order=0,
                    distance_meters=candidate.distance_meters,
                    duration_seconds=candidate.duration_seconds,
                    composite_cost=composite_cost,
                    geometry_geojson=candidate.geometry_geojson,
                    risk_score=risk_score,
                    risk_level=risk_level,
                    assessment_status=status,
                    matched_hazards=matched_sorted,
                    nearby_incident_count=len(matched_sorted),
                    deterministic_summary=summary,
                )
            )

        ranked = sorted(
            preliminary,
            key=lambda r: (r.composite_cost, r.risk_score, r.distance_meters),
        )
        return [
            ScoredCandidateResult(
                route_index=item.route_index,
                rank_order=idx,
                distance_meters=item.distance_meters,
                duration_seconds=item.duration_seconds,
                composite_cost=item.composite_cost,
                geometry_geojson=item.geometry_geojson,
                risk_score=item.risk_score,
                risk_level=item.risk_level,
                assessment_status=item.assessment_status,
                matched_hazards=item.matched_hazards,
                nearby_incident_count=item.nearby_incident_count,
                deterministic_summary=item.deterministic_summary,
            )
            for idx, item in enumerate(ranked, start=1)
        ]

