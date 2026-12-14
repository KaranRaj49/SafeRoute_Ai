"""Hybrid Karachi geocoder combining local gazetteer and Nominatim fallback."""

import math

from app.core.config import Settings
from app.services.geocoding.base import GeocodeCandidate
from app.services.geocoding.karachi_gazetteer import KARACHI_GAZETTEER, search_karachi_gazetteer
from app.services.geocoding.nominatim import NominatimGeocoder
from app.services.geojson_utils import validate_wgs84_coordinates

KARACHI_BOUNDS = {
    "min_lat": 24.70,
    "max_lat": 25.20,
    "min_lng": 66.80,
    "max_lng": 67.45,
}


def is_within_karachi_bounds(lat: float, lng: float) -> bool:
    """Return True if coordinates lie within the Karachi operational bounding box."""
    return (
        KARACHI_BOUNDS["min_lat"] <= lat <= KARACHI_BOUNDS["max_lat"]
        and KARACHI_BOUNDS["min_lng"] <= lng <= KARACHI_BOUNDS["max_lng"]
    )


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in meters between two WGS84 points."""
    r = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class HybridKarachiGeocoder:
    """Checks curated Karachi gazetteer first before falling back to Nominatim."""

    def __init__(self, settings: Settings, enable_nominatim: bool = True) -> None:
        self._nominatim = NominatimGeocoder(settings) if enable_nominatim else None

    def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
        gazetteer_hits = search_karachi_gazetteer(query)
        if gazetteer_hits and gazetteer_hits[0].confidence >= 0.85:
            return gazetteer_hits
        if self._nominatim is not None:
            nom_hits = self._nominatim.geocode(query, city_hint=city_hint)
            if nom_hits:
                return nom_hits
        return gazetteer_hits

    def reverse_geocode(self, lat: float, lng: float) -> str | None:
        """Validate coordinates, check nearest gazetteer landmark (< 400m), else Nominatim."""
        validate_wgs84_coordinates(lat, lng)
        nearest_label: str | None = None
        nearest_dist = 400.0
        for entry in KARACHI_GAZETTEER:
            dist = haversine_meters(lat, lng, entry.lat, entry.lng)
            if dist < nearest_dist:
                nearest_dist = dist
                nearest_label = entry.label
        if nearest_label is not None:
            return nearest_label
        if self._nominatim is not None:
            return self._nominatim.reverse_geocode(lat, lng)
        return None

