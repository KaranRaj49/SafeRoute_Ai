"""OSRM HTTP routing client with GeoJSON extraction and snap-distance checks."""

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError
from app.services.geojson_utils import validate_wgs84_coordinates
from app.services.routing.base import OsrmRouteCandidate, OsrmRouteResult

MAX_SNAP_DISTANCE_METERS = 500.0


class OSRMClient:
    """Queries OSRM /route/v1/driving for GeoJSON candidate routes."""

    def __init__(
        self,
        settings: Settings,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = settings.OSRM_BASE_URL.rstrip("/")
        self._timeout = settings.OSRM_TIMEOUT_SECONDS
        self._http_client = http_client

    def get_routes(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        alternatives: int = 3,
    ) -> OsrmRouteResult:
        validate_wgs84_coordinates(origin_lat, origin_lng)
        validate_wgs84_coordinates(dest_lat, dest_lng)

        # OSRM expects longitude,latitude order.
        coords = f"{origin_lng},{origin_lat};{dest_lng},{dest_lat}"
        url = f"{self._base_url}/route/v1/driving/{coords}"
        params: dict[str, str | int] = {
            "alternatives": alternatives,
            "overview": "full",
            "geometries": "geojson",
            "steps": "true",
        }

        try:
            if self._http_client is not None:
                resp = self._http_client.get(url, params=params, timeout=self._timeout)
                resp.raise_for_status()
                payload = resp.json()
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.get(url, params=params)
                    resp.raise_for_status()
                    payload = resp.json()
        except Exception as exc:
            raise ExternalServiceUnavailableError(
                "osrm",
                f"OSRM routing service failed: {type(exc).__name__}",
                retryable=True,
            ) from exc

        if payload.get("code") != "Ok":
            raise ExternalServiceUnavailableError(
                "osrm",
                f"OSRM returned non-Ok status: {payload.get('code', 'unknown')}",
                retryable=False,
            )

        snap_warnings: list[str] = []
        for idx, wp in enumerate(payload.get("waypoints", [])):
            snap_dist = float(wp.get("distance", 0.0))
            if snap_dist > MAX_SNAP_DISTANCE_METERS:
                role = "origin" if idx == 0 else "destination"
                snap_warnings.append(
                    f"OSRM snapped {role} {snap_dist:.0f}m away from requested coordinate."
                )

        candidates: list[OsrmRouteCandidate] = []
        for idx, route in enumerate(payload.get("routes", [])):
            geom = route.get("geometry")
            if not geom or geom.get("type") != "LineString":
                continue
            legs = route.get("legs") or []
            corridor_summary = str(legs[0].get("summary", "")) if legs else ""
            candidates.append(
                OsrmRouteCandidate(
                    route_index=idx,
                    distance_meters=float(route["distance"]),
                    duration_seconds=float(route["duration"]),
                    corridor_summary=corridor_summary,
                    geometry_geojson=geom,
                )
            )

        if not candidates:
            raise ExternalServiceUnavailableError(
                "osrm",
                "OSRM returned zero valid route geometries.",
                retryable=False,
            )

        return OsrmRouteResult(candidates=candidates, snap_warnings=snap_warnings)

