"""OSRM routing client that reliably yields up to 3 distinct route alternatives."""

from __future__ import annotations

import hashlib
import math
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import requests
from django.core.cache import cache

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"
USER_AGENT = "SpotterWeatherTruckRouting/1.0"
METERS_TO_MILES = 0.0006213711922373339

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": USER_AGENT})


class RoutingServiceError(Exception):
    """Raised when the routing API cannot return viable routes."""


def _call_osrm(waypoints: list[tuple[float, float]], alternatives: int = 3) -> list[dict[str, Any]]:
    coord_str = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in waypoints)
    url = f"{OSRM_BASE_URL}/{coord_str}"
    params = {
        "alternatives": str(alternatives) if len(waypoints) == 2 else "false",
        "overview": "simplified",
        "geometries": "geojson",
        "steps": "true",
    }
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = _SESSION.get(url, params=params, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("code") != "Ok":
                return []
            return payload.get("routes", [])
        except requests.RequestException as exc:
            last_exc = exc
            if attempt == 0:
                continue
    assert last_exc is not None
    raise last_exc


def _extract_route_name(route: dict[str, Any], index: int) -> str:
    """Derive a clean corridor label such as 'via I-80 W' from OSRM legs/steps."""
    leg_parts: list[str] = []
    for leg in route.get("legs", []):
        summary = (leg.get("summary") or "").strip()
        if summary:
            for part in (p.strip() for p in summary.split(",")):
                if part and part not in leg_parts:
                    leg_parts.append(part)

    if leg_parts:
        return "via " + ", ".join(leg_parts[:3])

    road_scores: dict[str, float] = {}
    for leg in route.get("legs", []):
        for step in leg.get("steps", []):
            ref = (step.get("ref") or "").strip()
            name = (step.get("name") or "").strip()
            label = ref or name
            if label:
                road_scores[label] = road_scores.get(label, 0.0) + float(step.get("distance", 0.0))

    if road_scores:
        top = sorted(road_scores.items(), key=lambda item: item[1], reverse=True)[:2]
        return "via " + " / ".join(name for name, _ in top)
    return f"Route Option {index + 1}"


def _route_signature(route: dict[str, Any]) -> tuple[float, float, list[tuple[float, float]]]:
    """Sample 9 evenly spaced points along a route to detect near-duplicate alternatives."""
    coords = route.get("geometry", {}).get("coordinates", [])
    if not coords:
        return (0.0, 0.0, [])
    sample_indices = [int(i * (len(coords) - 1) / 8) for i in range(9)] if len(coords) >= 9 else range(len(coords))
    samples = [(float(coords[i][1]), float(coords[i][0])) for i in sample_indices]
    return (float(route.get("distance", 0.0)), float(route.get("duration", 0.0)), samples)


def _are_routes_similar(sig_a: tuple, sig_b: tuple) -> bool:
    dist_a, _, pts_a = sig_a
    dist_b, _, pts_b = sig_b
    if not pts_a or not pts_b or len(pts_a) != len(pts_b):
        return False

    # Compute average point-to-point separation in degrees (~69 mi per degree lat).
    sep_deg = sum(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(pts_a, pts_b)) / len(pts_a)
    route_span_deg = max(math.hypot(pts_a[-1][0] - pts_a[0][0], pts_a[-1][1] - pts_a[0][1]), 0.1)
    rel_dist_diff = abs(dist_a - dist_b) / max(dist_a, 1.0)
    return (sep_deg / route_span_deg) < 0.04 and rel_dist_diff < 0.03


def _perpendicular_waypoints(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[tuple[float, float]]:
    """Build lateral midpoint offsets to discover distinct highway corridors when OSRM returns <3."""
    lat1, lon1 = origin
    lat2, lon2 = destination
    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0

    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    cos_lat = max(math.cos(math.radians(mid_lat)), 0.2)
    # Vector perpendicular to origin->destination in approximate planar coords.
    perp_lat = -d_lon * cos_lat
    perp_lon = d_lat / cos_lat
    norm = math.hypot(perp_lat, perp_lon)
    if norm < 1e-5:
        return []

    span = math.hypot(d_lat, d_lon * cos_lat)
    unit_lat = perp_lat / norm
    unit_lon = perp_lon / norm

    candidates: list[tuple[float, float]] = []
    for fraction in (0.14, -0.14, 0.25, -0.25):
        w_lat = max(-85.0, min(85.0, mid_lat + unit_lat * span * fraction))
        w_lon = max(-180.0, min(180.0, mid_lon + unit_lon * span * fraction))
        candidates.append((w_lat, w_lon))
    return candidates


def fetch_three_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[dict[str, Any]]:
    """Fetch up to 3 distinct driving routes between origin (lat, lon) and destination (lat, lon)."""
    cache_key = "osrm:" + hashlib.sha256(
        f"{origin[0]:.4f},{origin[1]:.4f}->{destination[0]:.4f},{destination[1]:.4f}".encode()
    ).hexdigest()
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        primary_routes = _call_osrm([origin, destination], alternatives=3)
    except requests.RequestException as exc:
        raise RoutingServiceError(f"Routing service unavailable: {exc}") from exc

    if not primary_routes:
        raise RoutingServiceError("No drivable truck route found between origin and destination.")

    selected: list[dict[str, Any]] = []
    signatures: list[tuple] = []

    def try_add(raw_route: dict[str, Any], is_detour: bool = False) -> None:
        if len(selected) >= 3:
            return
        sig = _route_signature(raw_route)
        if any(_are_routes_similar(sig, existing) for existing in signatures):
            return
        # Avoid absurdly long detours (>1.65x primary route distance in meters).
        if signatures and float(raw_route.get("distance", 0.0)) > signatures[0][0] * 1.65:
            return
        signatures.append(sig)
        idx = len(selected)
        selected.append(
            {
                "id": f"route-{idx + 1}",
                "name": _extract_route_name(raw_route, idx),
                "is_synthetic_alternative": is_detour,
                "distance_miles": round(float(raw_route["distance"]) * METERS_TO_MILES, 2),
                "duration_seconds": round(float(raw_route["duration"]), 1),
                "geometry": raw_route["geometry"],
                "legs": raw_route.get("legs", []),
            }
        )

    for route in primary_routes:
        try_add(route, is_detour=False)

    # If OSRM returned fewer than 3 distinct alternatives, query parallel detour corridors
    # in small batches of 2 to avoid rate-limiting the public OSRM demo server.
    if len(selected) < 3:
        waypoints = _perpendicular_waypoints(origin, destination)
        for batch_start in range(0, len(waypoints), 2):
            if len(selected) >= 3:
                break
            batch = waypoints[batch_start : batch_start + 2]
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(_call_osrm, [origin, wp, destination], 1) for wp in batch]
                for fut in futures:
                    if len(selected) >= 3:
                        break
                    try:
                        detour_routes = fut.result(timeout=25)
                    except Exception:
                        continue
                    for r in detour_routes:
                        try_add(r, is_detour=True)

    cache.set(cache_key, selected, timeout=900)
    return selected
