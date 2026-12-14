"""GeoJSON RFC 7946 formatting and coordinate validation helpers."""

import math
from typing import Any

from app.core.exceptions import ValidationDomainError


def validate_wgs84_coordinates(lat: float, lng: float) -> tuple[float, float]:
    """Validate finite WGS84 latitude/longitude bounds."""
    if not (math.isfinite(lat) and math.isfinite(lng)):
        raise ValidationDomainError("Coordinates must be finite numbers.")
    if not (-90.0 <= lat <= 90.0):
        raise ValidationDomainError(
            "Latitude must be between -90.0 and 90.0 degrees.",
            details={"latitude": lat},
        )
    if not (-180.0 <= lng <= 180.0):
        raise ValidationDomainError(
            "Longitude must be between -180.0 and 180.0 degrees.",
            details={"longitude": lng},
        )
    return float(lat), float(lng)


def route_to_geojson_feature(
    *,
    geometry: dict[str, Any],
    properties: dict[str, Any],
) -> dict[str, Any]:
    """Wrap a GeoJSON LineString geometry and route metrics into a GeoJSON Feature."""
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": properties,
    }


def hazard_to_geojson_feature(
    *,
    lat: float,
    lng: float,
    properties: dict[str, Any],
) -> dict[str, Any]:
    """Convert a hazard coordinate and metadata into a GeoJSON Point Feature."""
    validate_wgs84_coordinates(lat, lng)
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [lng, lat],
        },
        "properties": properties,
    }


def to_feature_collection(features: list[dict[str, Any]]) -> dict[str, Any]:
    """Bundle GeoJSON Features into a standard FeatureCollection."""
    return {
        "type": "FeatureCollection",
        "features": features,
    }

