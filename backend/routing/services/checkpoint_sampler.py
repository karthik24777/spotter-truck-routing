"""Sample weather checkpoints every 10 / 25 / 50 miles with ETA interpolation."""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

EARTH_RADIUS_MILES = 3958.7613
ALLOWED_INTERVALS = (10, 25, 50)


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in statute miles between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_MILES * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _extract_timed_segments(route: dict[str, Any]) -> list[tuple[float, float, float, float, float]]:
    """Build ordered route segments: (lat1, lon1, lat2, lon2, duration_seconds)."""
    segments: list[tuple[float, float, float, float, float]] = []
    legs = route.get("legs") or []

    for leg in legs:
        steps = leg.get("steps") or []
        for step in steps:
            coords = step.get("geometry", {}).get("coordinates", [])
            step_duration = float(step.get("duration", 0.0))
            if len(coords) < 2:
                continue

            sub_lengths: list[float] = []
            for idx in range(len(coords) - 1):
                lon_a, lat_a = float(coords[idx][0]), float(coords[idx][1])
                lon_b, lat_b = float(coords[idx + 1][0]), float(coords[idx + 1][1])
                sub_lengths.append(haversine_miles(lat_a, lon_a, lat_b, lon_b))

            total_len = sum(sub_lengths)
            for idx, seg_len in enumerate(sub_lengths):
                lon_a, lat_a = float(coords[idx][0]), float(coords[idx][1])
                lon_b, lat_b = float(coords[idx + 1][0]), float(coords[idx + 1][1])
                if total_len > 0:
                    seg_dur = step_duration * (seg_len / total_len)
                else:
                    seg_dur = step_duration / max(len(sub_lengths), 1)
                segments.append((lat_a, lon_a, lat_b, lon_b, seg_dur))

    if segments:
        return segments

    # Fallback: distribute total duration evenly by distance along full route geometry.
    coords = route.get("geometry", {}).get("coordinates", [])
    total_duration = float(route.get("duration_seconds", 0.0))
    if len(coords) < 2:
        return []
    lengths = [
        haversine_miles(float(coords[i][1]), float(coords[i][0]), float(coords[i + 1][1]), float(coords[i + 1][0]))
        for i in range(len(coords) - 1)
    ]
    total_len = sum(lengths) or 1.0
    for i, seg_len in enumerate(lengths):
        segments.append(
            (
                float(coords[i][1]),
                float(coords[i][0]),
                float(coords[i + 1][1]),
                float(coords[i + 1][0]),
                total_duration * (seg_len / total_len),
            )
        )
    return segments


def sample_route_checkpoints(
    route: dict[str, Any],
    interval_miles: int,
    departure_utc: datetime,
) -> list[dict[str, Any]]:
    """Sample checkpoints at mile 0, every `interval_miles`, and destination with ETA."""
    segments = _extract_timed_segments(route)
    if not segments:
        return []

    target_total_miles = float(route.get("distance_miles", 0.0))
    target_total_duration = float(route.get("duration_seconds", 0.0))

    raw_seg_miles = [haversine_miles(a, b, c, d) for (a, b, c, d, _) in segments]
    raw_total_miles = sum(raw_seg_miles)
    raw_total_duration = sum(seg[4] for seg in segments)

    dist_scale = (target_total_miles / raw_total_miles) if target_total_miles > 0 and raw_total_miles > 0 else 1.0
    dur_scale = (target_total_duration / raw_total_duration) if target_total_duration > 0 and raw_total_duration > 0 else 1.0

    # Build cumulative distance/time profile along route vertices.
    cum_miles: list[float] = [0.0]
    cum_secs: list[float] = [0.0]
    points: list[tuple[float, float]] = [(segments[0][0], segments[0][1])]

    running_m = 0.0
    running_s = 0.0
    for (lat1, lon1, lat2, lon2, seg_dur), raw_m in zip(segments, raw_seg_miles):
        running_m += raw_m * dist_scale
        running_s += seg_dur * dur_scale
        points.append((lat2, lon2))
        cum_miles.append(running_m)
        cum_secs.append(running_s)

    total_m = cum_miles[-1]
    targets: list[float] = [0.0]
    step_m = float(interval_miles)
    next_m = step_m
    while next_m < total_m - 0.5:
        targets.append(next_m)
        next_m += step_m
    if total_m > 0.1:
        targets.append(total_m)

    checkpoints: list[dict[str, Any]] = []
    seg_idx = 0
    num_pts = len(cum_miles)

    for cp_idx, target_m in enumerate(targets):
        while seg_idx < num_pts - 2 and cum_miles[seg_idx + 1] < target_m:
            seg_idx += 1

        m_start = cum_miles[seg_idx]
        m_end = cum_miles[seg_idx + 1]
        s_start = cum_secs[seg_idx]
        s_end = cum_secs[seg_idx + 1]
        lat_a, lon_a = points[seg_idx]
        lat_b, lon_b = points[seg_idx + 1]

        frac = (target_m - m_start) / (m_end - m_start) if (m_end - m_start) > 1e-9 else 0.0
        frac = max(0.0, min(1.0, frac))

        lat = lat_a + (lat_b - lat_a) * frac
        lon = lon_a + (lon_b - lon_a) * frac
        eta_seconds = s_start + (s_end - s_start) * frac
        eta_dt = departure_utc + timedelta(seconds=eta_seconds)

        checkpoints.append(
            {
                "index": cp_idx,
                "mile": round(target_m, 1),
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "eta_seconds": round(eta_seconds, 1),
                "eta_iso": eta_dt.isoformat(),
                "is_origin": cp_idx == 0,
                "is_destination": cp_idx == len(targets) - 1,
            }
        )

    return checkpoints


def simplify_polyline(coordinates: list[list[float]], max_points: int = 450) -> list[list[float]]:
    """Uniformly thin oversized route geometries for smooth 60fps WebGL map rendering."""
    n = len(coordinates)
    if n <= max_points:
        return coordinates
    step = (n - 1) / (max_points - 1)
    sampled = [coordinates[round(i * step)] for i in range(max_points - 1)]
    sampled.append(coordinates[-1])
    return sampled
