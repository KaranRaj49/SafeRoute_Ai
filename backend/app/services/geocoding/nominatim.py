"""OpenStreetMap Nominatim geocoding provider bounded to Karachi."""

import logging
import threading
import time

import httpx

from app.core.config import Settings
from app.services.geocoding.base import GeocodeCandidate

logger = logging.getLogger(__name__)


class NominatimGeocoder:
    """Rate-limited Nominatim OSM search client bounded to Karachi, Pakistan."""

    _rate_lock = threading.Lock()
    _last_request_ts: float = 0.0

    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.NOMINATIM_BASE_URL.rstrip("/")
        self._user_agent = settings.NOMINATIM_USER_AGENT

    def geocode(self, query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]:
        """Query Nominatim bounded to Karachi viewbox, returning up to 5 candidates."""
        with self._rate_lock:
            elapsed = time.monotonic() - self._last_request_ts
            if elapsed < 1.0:
                time.sleep(1.0 - elapsed)
            self._last_request_ts = time.monotonic()

        q_text = query if city_hint.lower() in query.lower() else f"{query}, {city_hint}, Pakistan"
        params: dict[str, str | int] = {
            "q": q_text,
            "format": "jsonv2",
            "limit": 5,
            "bounded": 1,
            "viewbox": "66.80,25.20,67.45,24.70",
        }
        headers = {"User-Agent": self._user_agent}

        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(f"{self._base_url}/search", params=params, headers=headers)
                resp.raise_for_status()
                items = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Nominatim lookup failed for '%s': %s", query, type(exc).__name__)
            return []

        candidates: list[GeocodeCandidate] = []
        for idx, item in enumerate(items):
            try:
                lat = float(item["lat"])
                lng = float(item["lon"])
                label = str(item.get("display_name", query))[:280]
                importance = float(item.get("importance", 0.5))
                conf = max(0.35, min(0.92, importance - idx * 0.05))
                candidates.append(
                    GeocodeCandidate(
                        label=label,
                        lat=lat,
                        lng=lng,
                        confidence=round(conf, 3),
                        source="nominatim",
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return candidates

    def reverse_geocode(self, lat: float, lng: float) -> str | None:
        """Reverse geocode coordinates via Nominatim, returning display name or None."""
        with self._rate_lock:
            elapsed = time.monotonic() - self._last_request_ts
            if elapsed < 1.0:
                time.sleep(1.0 - elapsed)
            self._last_request_ts = time.monotonic()

        params: dict[str, str | float] = {
            "lat": lat,
            "lon": lng,
            "format": "jsonv2",
        }
        headers = {"User-Agent": self._user_agent}
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(f"{self._base_url}/reverse", params=params, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                display = data.get("display_name")
                return str(display)[:280] if display else None
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Nominatim reverse lookup failed: %s", type(exc).__name__)
            return None
