"""Agent 2: Location Verification Agent — resolves and validates coordinates."""

from typing import Any, Literal

from app.graph.state import LocationAmbiguity, LocationVerificationOutput, VerifiedPoint
from app.services.geocoding.base import GeocodingProvider
from app.services.geocoding.hybrid import haversine_meters, is_within_karachi_bounds


class LocationVerificationAgent:
    """Specialist Agent 2: Deterministic coordinate validation & ambiguity detection."""

    def __init__(self, geocoder: GeocodingProvider) -> None:
        self._geocoder = geocoder

    def _resolve_single(
        self,
        *,
        field: Literal["hazard", "origin", "destination"],
        query_text: str | None,
        explicit_lat: float | None,
        explicit_lng: float | None,
        clarification: dict[str, Any] | None,
    ) -> tuple[VerifiedPoint | None, LocationAmbiguity | None, bool]:
        # 1. Apply human clarification if already provided for this field
        if clarification is not None:
            selected = clarification.get("selected_candidate")
            if selected and "lat" in selected and "lng" in selected:
                lat, lng = float(selected["lat"]), float(selected["lng"])
                in_bounds = is_within_karachi_bounds(lat, lng)
                return (
                    VerifiedPoint(
                        label=str(selected.get("label", query_text or field)),
                        lat=lat,
                        lng=lng,
                        confidence=1.0,
                        within_karachi_bounds=in_bounds,
                    ),
                    None,
                    not in_bounds,
                )
            if clarification.get("custom_lat") is not None and clarification.get("custom_lng") is not None:
                lat = float(clarification["custom_lat"])
                lng = float(clarification["custom_lng"])
                in_bounds = is_within_karachi_bounds(lat, lng)
                return (
                    VerifiedPoint(
                        label=query_text or f"Confirmed {field} pin",
                        lat=lat,
                        lng=lng,
                        confidence=1.0,
                        within_karachi_bounds=in_bounds,
                    ),
                    None,
                    not in_bounds,
                )

        # 2. Explicit coordinates provided directly by caller
        if explicit_lat is not None and explicit_lng is not None:
            in_bounds = is_within_karachi_bounds(explicit_lat, explicit_lng)
            return (
                VerifiedPoint(
                    label=query_text or f"{explicit_lat:.4f}, {explicit_lng:.4f}",
                    lat=explicit_lat,
                    lng=explicit_lng,
                    confidence=1.0,
                    within_karachi_bounds=in_bounds,
                ),
                None,
                not in_bounds,
            )

        # 3. Geocode text query via HybridKarachiGeocoder
        if not query_text or not query_text.strip():
            return (
                None,
                LocationAmbiguity(
                    field=field,
                    query="",
                    reason="No location text or coordinates provided.",
                    candidates=[],
                ),
                False,
            )

        candidates = self._geocoder.geocode(query_text.strip(), city_hint="Karachi")
        if not candidates:
            return (
                None,
                LocationAmbiguity(
                    field=field,
                    query=query_text,
                    reason=f"No matching location found for '{query_text}'.",
                    candidates=[],
                ),
                False,
            )

        if len(candidates) >= 2:
            top, second = candidates[0], candidates[1]
            dist_m = haversine_meters(top.lat, top.lng, second.lat, second.lng)
            if abs(top.confidence - second.confidence) < 0.15 and dist_m > 500.0:
                return (
                    None,
                    LocationAmbiguity(
                        field=field,
                        query=query_text,
                        reason=f"Multiple distinct candidates match '{query_text}'.",
                        candidates=[c.model_dump() for c in candidates[:4]],
                    ),
                    False,
                )

        best = candidates[0]
        in_bounds = is_within_karachi_bounds(best.lat, best.lng)
        return (
            VerifiedPoint(
                label=best.label,
                lat=best.lat,
                lng=best.lng,
                confidence=best.confidence,
                within_karachi_bounds=in_bounds,
            ),
            None,
            not in_bounds,
        )

    def run(
        self,
        *,
        workflow_mode: Literal["hazard_intake", "route_assessment"],
        hazard_location_text: str | None = None,
        origin_text: str | None = None,
        destination_text: str | None = None,
        explicit_coordinates: dict[str, Any] | None = None,
        clarification_response: dict[str, Any] | None = None,
    ) -> LocationVerificationOutput:
        coords = explicit_coordinates or {}
        resolved: dict[str, VerifiedPoint] = {}
        ambiguities: list[LocationAmbiguity] = []
        oob_warning = False

        if workflow_mode == "hazard_intake":
            pt, amb, oob = self._resolve_single(
                field="hazard",
                query_text=hazard_location_text,
                explicit_lat=coords.get("lat"),
                explicit_lng=coords.get("lng"),
                clarification=clarification_response,
            )
            if pt:
                resolved["hazard"] = pt
            if amb:
                ambiguities.append(amb)
            oob_warning = oob_warning or oob
        else:
            for role, text_val, lat_k, lng_k in (
                ("origin", origin_text, "origin_lat", "origin_lng"),
                ("destination", destination_text, "destination_lat", "destination_lng"),
            ):
                role_clar = (
                    clarification_response
                    if clarification_response and clarification_response.get("field") in (role, None)
                    else None
                )
                pt, amb, oob = self._resolve_single(
                    field=role,  # type: ignore[arg-type]
                    query_text=text_val,
                    explicit_lat=coords.get(lat_k),
                    explicit_lng=coords.get(lng_k),
                    clarification=role_clar,
                )
                if pt:
                    resolved[role] = pt
                if amb:
                    ambiguities.append(amb)
                oob_warning = oob_warning or oob

        return LocationVerificationOutput(
            resolved_locations=resolved,
            ambiguous=len(ambiguities) > 0,
            ambiguities=ambiguities,
            out_of_bounds_warning=oob_warning,
        )

