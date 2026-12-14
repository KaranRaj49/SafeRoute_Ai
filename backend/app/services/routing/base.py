"""Routing provider protocol and OSRM route candidate schemas."""

from typing import Any, Protocol

from pydantic import BaseModel, Field


class OsrmRouteCandidate(BaseModel):
    """Single candidate route returned by OSRM."""

    route_index: int
    distance_meters: float
    duration_seconds: float
    corridor_summary: str = ""
    geometry_geojson: dict[str, Any]


class OsrmRouteResult(BaseModel):
    """Full OSRM response including snap warnings."""

    candidates: list[OsrmRouteCandidate] = Field(default_factory=list)
    snap_warnings: list[str] = Field(default_factory=list)


class RoutingProvider(Protocol):
    """Abstract routing provider interface."""

    def get_routes(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        alternatives: int = 3,
    ) -> OsrmRouteResult: ...

