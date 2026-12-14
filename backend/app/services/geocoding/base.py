"""Geocoding provider interface and candidate schemas."""

from typing import Protocol

from pydantic import BaseModel, Field


class GeocodeCandidate(BaseModel):
    """Single resolved geographic candidate."""

    label: str
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    confidence: float = Field(ge=0.0, le=1.0)
    source: str = "gazetteer"


class GeocodingProvider(Protocol):
    """Abstract geocoding provider interface."""

    def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]: ...

    def reverse_geocode(self, lat: float, lng: float) -> str | None: ...

