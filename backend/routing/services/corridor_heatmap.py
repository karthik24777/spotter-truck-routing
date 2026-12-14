"""Build a 0-48 hour weather risk heatmap grid along the multi-route trip corridor."""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

from .risk_engine import evaluate_checkpoint_risk
from .weather_client import sample_weather_at_time

CORRIDOR_MAX_POINTS = 72
FORECAST_HOURS = 49  # Hours 0..48 inclusive


def _sample_corridor_points(routes: list[dict[str, Any]]) -> list[tuple[float, float]]:
    """Collect spine + flanking corridor points across all routes, spatially deduplicated."""
    raw_points: list[tuple[float, float]] = []

    for route in routes:
        coords = route.get("geometry", {}).get("coordinates", [])
        if len(coords) < 2:
            continue

        spine_count = min(16, max(10, len(coords) // 12))
        step = (len(coords) - 1) / max(spine_count - 1, 1)
        indices = [round(i * step) for i in range(spine_count)]

        for idx in indices:
            lon, lat = float(coords[idx][0]), float(coords[idx][1])
            raw_points.append((lat, lon))

            # Add left/right corridor flanks (~16 miles perpendicular to local tangent).
            prev_idx = max(0, idx - 2)
            next_idx = min(len(coords) - 1, idx + 2)
            d_lat = float(coords[next_idx][1]) - float(coords[prev_idx][1])
            d_lon = float(coords[next_idx][0]) - float(coords[prev_idx][0])
            cos_lat = max(math.cos(math.radians(lat)), 0.2)
            perp_lat = -d_lon * cos_lat
            perp_lon = d_lat / cos_lat
            norm = math.hypot(perp_lat, perp_lon)
            if norm > 1e-6:
                offset_deg = 0.24  # ~16.5 miles
                raw_points.append((lat + (perp_lat / norm) * offset_deg, lon + (perp_lon / norm) * offset_deg))
                raw_points.append((lat - (perp_lat / norm) * offset_deg, lon - (perp_lon / norm) * offset_deg))

    # Deduplicate onto ~0.16 deg (~11 mi) cells so Open-Meteo stays compact and fast.
    deduped: list[tuple[float, float]] = []
    seen_cells: set[tuple[int, int]] = set()
    cell_deg = 0.16
    for lat, lon in raw_points:
        cell = (round(lat / cell_deg), round(lon / cell_deg))
        if cell in seen_cells:
            continue
        seen_cells.add(cell)
        deduped.append((round(lat, 4), round(lon, 4)))
        if len(deduped) >= CORRIDOR_MAX_POINTS:
            break

    return deduped


def get_corridor_coordinates(routes: list[dict[str, Any]]) -> list[tuple[float, float]]:
    """Public helper returning the corridor points to include in weather fetching."""
    return _sample_corridor_points(routes)


def build_corridor_heatmap(
    corridor_points: list[tuple[float, float]],
    series_map: dict[tuple[float, float], dict[str, Any]],
    departure_utc: datetime,
    load_weight_lbs: float,
) -> dict[str, Any]:
    """Produce a compact 0-48h matrix of risk, wind, rain, and snow for each corridor point."""
    timestamps = [
        (departure_utc + timedelta(hours=h)).isoformat()
        for h in range(FORECAST_HOURS)
    ]

    points_payload: list[dict[str, Any]] = []
    for lat, lon in corridor_points:
        risk_scores: list[int] = []
        wind_vals: list[float] = []
        rain_vals: list[float] = []
        snow_vals: list[float] = []

        for h in range(FORECAST_HOURS):
            ts = departure_utc + timedelta(hours=h)
            wx = sample_weather_at_time(series_map, lat, lon, ts)
            risk = evaluate_checkpoint_risk(
                wind_mph=wx["wind_mph"],
                rain_in_hr=wx["rain_in_hr"],
                snow_in_hr=wx["snow_in_hr"],
                load_weight_lbs=load_weight_lbs,
            )
            risk_scores.append(int(risk.level))
            wind_vals.append(wx["wind_mph"])
            rain_vals.append(wx["rain_in_hr"])
            snow_vals.append(wx["snow_in_hr"])

        points_payload.append(
            {
                "lat": lat,
                "lon": lon,
                "risk": risk_scores,
                "wind": wind_vals,
                "rain": rain_vals,
                "snow": snow_vals,
            }
        )

    return {
        "hours": FORECAST_HOURS,
        "timestamps": timestamps,
        "points": points_payload,
    }
