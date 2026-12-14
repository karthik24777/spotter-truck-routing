"""REST API views for geocoding and weather-aware truck route analysis."""

from __future__ import annotations

from datetime import datetime, timedelta

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from .serializers import AnalyzeRoutesSerializer
from .services.checkpoint_sampler import sample_route_checkpoints, simplify_polyline
from .services.corridor_heatmap import (
    FORECAST_HOURS,
    build_corridor_heatmap,
    get_corridor_coordinates,
)
from .services.geocoding import GeocodingError, resolve_location, search_places
from .services.osrm_client import RoutingServiceError, fetch_three_routes
from .services.risk_engine import (
    evaluate_checkpoint_risk,
    rank_routes,
    summarize_route_risk,
)
from .services.weather_client import (
    WeatherServiceError,
    fetch_weather_series_for_points,
    sample_weather_at_time,
)


@api_view(["GET"])
def health_check(_request: Request) -> Response:
    """Simple readiness probe for hosting platforms."""
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode_places(request: Request) -> Response:
    """Autocomplete places using Photon/Nominatim."""
    query = str(request.query_params.get("q", "")).strip()
    if len(query) < 2:
        return Response({"results": []})
    results = search_places(query, limit=6)
    return Response({"results": results})


@api_view(["POST"])
def analyze_routes(request: Request) -> Response:
    """Generate 3 routes, sample ETA weather checkpoints, apply risk/load rules, and rank routes."""
    serializer = AnalyzeRoutesSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"error": "Invalid request parameters", "details": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    departure_utc: datetime = data["departure_time"]
    load_weight_lbs: float = float(data["load_weight_lbs"])
    interval_miles: int = int(data["interval_miles"])

    try:
        origin = resolve_location(
            data["origin"],
            lat=data.get("origin_lat"),
            lon=data.get("origin_lon"),
        )
        destination = resolve_location(
            data["destination"],
            lat=data.get("destination_lat"),
            lon=data.get("destination_lon"),
        )
    except GeocodingError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    if abs(origin["lat"] - destination["lat"]) < 1e-4 and abs(origin["lon"] - destination["lon"]) < 1e-4:
        return Response(
            {"error": "Origin and destination must be different locations."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        raw_routes = fetch_three_routes(
            (origin["lat"], origin["lon"]),
            (destination["lat"], destination["lon"]),
        )
    except RoutingServiceError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    # Sample checkpoints along all routes first so we can fetch all weather in one batch.
    route_checkpoints: list[list[dict]] = []
    max_eta_utc = departure_utc + timedelta(hours=FORECAST_HOURS - 1)
    all_weather_points: list[tuple[float, float]] = []

    for route in raw_routes:
        cps = sample_route_checkpoints(route, interval_miles, departure_utc)
        route_checkpoints.append(cps)
        for cp in cps:
            all_weather_points.append((cp["lat"], cp["lon"]))
            eta_dt = datetime.fromisoformat(cp["eta_iso"])
            if eta_dt > max_eta_utc:
                max_eta_utc = eta_dt

    corridor_points = get_corridor_coordinates(raw_routes)
    all_weather_points.extend(corridor_points)

    try:
        series_map = fetch_weather_series_for_points(
            all_weather_points,
            window_start_utc=departure_utc,
            window_end_utc=max_eta_utc,
        )
    except WeatherServiceError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    enriched_routes: list[dict] = []
    for route, cps in zip(raw_routes, route_checkpoints):
        evaluated_cps: list[dict] = []
        for cp in cps:
            eta_dt = datetime.fromisoformat(cp["eta_iso"])
            wx = sample_weather_at_time(series_map, cp["lat"], cp["lon"], eta_dt)
            risk = evaluate_checkpoint_risk(
                wind_mph=wx["wind_mph"],
                rain_in_hr=wx["rain_in_hr"],
                snow_in_hr=wx["snow_in_hr"],
                load_weight_lbs=load_weight_lbs,
            )
            evaluated_cps.append(
                {
                    **cp,
                    "weather": wx,
                    "risk": risk.to_dict(),
                }
            )

        risk_summary = summarize_route_risk(evaluated_cps, route["distance_miles"])
        simplified_coords = simplify_polyline(route["geometry"]["coordinates"], max_points=450)

        enriched_routes.append(
            {
                "id": route["id"],
                "name": route["name"],
                "is_synthetic_alternative": route["is_synthetic_alternative"],
                "distance_miles": route["distance_miles"],
                "duration_seconds": route["duration_seconds"],
                "geometry": {
                    "type": "LineString",
                    "coordinates": simplified_coords,
                },
                "risk_summary": risk_summary,
                "checkpoints": evaluated_cps,
            }
        )

    ranked_routes = rank_routes(enriched_routes)
    heatmap = build_corridor_heatmap(
        corridor_points=corridor_points,
        series_map=series_map,
        departure_utc=departure_utc,
        load_weight_lbs=load_weight_lbs,
    )

    return Response(
        {
            "origin": origin,
            "destination": destination,
            "departure_time_iso": departure_utc.isoformat(),
            "load_weight_lbs": load_weight_lbs,
            "interval_miles": interval_miles,
            "recommended_route_id": ranked_routes[0]["id"] if ranked_routes else None,
            "routes": ranked_routes,
            "heatmap": heatmap,
        }
    )
