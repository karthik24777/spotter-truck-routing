"""Geocoding and place autocomplete backed by Photon (OSM) with Nominatim fallback."""

from __future__ import annotations

import hashlib
import re
from typing import Any

import requests
from django.core.cache import cache

PHOTON_URL = "https://photon.komoot.io/api/"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "SpotterWeatherTruckRouting/1.0 (https://github.com/spotter-routing)"

_COORD_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


class GeocodingError(Exception):
    """Raised when an origin or destination cannot be geocoded."""


def parse_coordinates(text: str) -> tuple[float, float] | None:
    """Parse 'lat, lon' strings directly when supplied by the user."""
    match = _COORD_RE.match(text)
    if not match:
        return None
    lat = float(match.group(1))
    lon = float(match.group(2))
    if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
        return lat, lon
    return None


def _format_photon_label(props: dict[str, Any]) -> str:
    parts = [
        props.get("name"),
        props.get("city") or props.get("town") or props.get("village") or props.get("county"),
        props.get("state"),
        props.get("country"),
    ]
    deduped: list[str] = []
    for part in parts:
        if part and part not in deduped:
            deduped.append(str(part))
    return ", ".join(deduped) or "Selected Location"


def search_places(query: str, limit: int = 6) -> list[dict[str, Any]]:
    """Return geocoding suggestions for autocomplete."""
    cleaned = query.strip()
    if len(cleaned) < 2:
        return []

    coords = parse_coordinates(cleaned)
    if coords:
        lat, lon = coords
        return [{"label": f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon}]

    cache_key = "geo:" + hashlib.sha256(f"{cleaned.lower()}:{limit}".encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    results: list[dict[str, Any]] = []
    try:
        resp = requests.get(
            PHOTON_URL,
            params={"q": cleaned, "limit": limit, "lang": "en"},
            headers={"User-Agent": USER_AGENT},
            timeout=6,
        )
        resp.raise_for_status()
        features = resp.json().get("features", [])
        seen: set[str] = set()
        for feat in features:
            geom = feat.get("geometry", {})
            coords_pair = geom.get("coordinates", [])
            if len(coords_pair) < 2:
                continue
            lon, lat = float(coords_pair[0]), float(coords_pair[1])
            label = _format_photon_label(feat.get("properties", {}))
            if label in seen:
                continue
            seen.add(label)
            results.append({"label": label, "lat": round(lat, 6), "lon": round(lon, 6)})
    except requests.RequestException:
        results = _search_nominatim(cleaned, limit)

    if not results:
        results = _search_nominatim(cleaned, limit)

    if results:
        cache.set(cache_key, results, timeout=3600)
    return results


def _search_nominatim(query: str, limit: int) -> list[dict[str, Any]]:
    try:
        resp = requests.get(
            NOMINATIM_URL,
            params={"q": query, "format": "jsonv2", "limit": limit},
            headers={"User-Agent": USER_AGENT},
            timeout=8,
        )
        resp.raise_for_status()
        items = resp.json()
        return [
            {
                "label": item.get("display_name", query),
                "lat": round(float(item["lat"]), 6),
                "lon": round(float(item["lon"]), 6),
            }
            for item in items
            if "lat" in item and "lon" in item
        ]
    except requests.RequestException:
        return []


def resolve_location(
    query: str,
    lat: float | None = None,
    lon: float | None = None,
) -> dict[str, Any]:
    """Resolve user-supplied coordinates or location query to {label, lat, lon}."""
    if lat is not None and lon is not None:
        return {"label": query.strip() or f"{lat:.4f}, {lon:.4f}", "lat": float(lat), "lon": float(lon)}

    coords = parse_coordinates(query)
    if coords:
        return {"label": f"{coords[0]:.4f}, {coords[1]:.4f}", "lat": coords[0], "lon": coords[1]}

    matches = search_places(query, limit=1)
    if not matches:
        raise GeocodingError(f"Could not find location matching '{query}'. Try selecting a suggestion.")
    return matches[0]
