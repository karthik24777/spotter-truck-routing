"""API view tests with mocked external routing and weather clients."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient


def _mock_osrm_routes():
    return [
        {
            "id": "route-1",
            "name": "via I-80 W",
            "is_synthetic_alternative": False,
            "distance_miles": 50.0,
            "duration_seconds": 3000.0,
            "geometry": {
                "type": "LineString",
                "coordinates": [[-96.0, 41.2], [-96.5, 41.2], [-97.0, 41.2]],
            },
            "legs": [],
        },
        {
            "id": "route-2",
            "name": "via US-30 W",
            "is_synthetic_alternative": False,
            "distance_miles": 55.0,
            "duration_seconds": 3600.0,
            "geometry": {
                "type": "LineString",
                "coordinates": [[-96.0, 41.2], [-96.5, 41.5], [-97.0, 41.2]],
            },
            "legs": [],
        },
    ]


class RoutingApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

    @patch("routing.views.fetch_weather_series_for_points")
    @patch("routing.views.fetch_three_routes")
    @patch("routing.views.resolve_location")
    def test_analyze_routes_applies_load_rules_and_builds_48h_heatmap(
        self,
        mock_resolve,
        mock_routes,
        mock_weather,
    ):
        mock_resolve.side_effect = [
            {"label": "Omaha, NE", "lat": 41.2, "lon": -96.0},
            {"label": "Lincoln, NE", "lat": 41.2, "lon": -97.0},
        ]
        mock_routes.return_value = _mock_osrm_routes()

        dep = (datetime.now(timezone.utc) + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        times = [dep + timedelta(hours=h) for h in range(52)]

        def fake_series(points, window_start_utc, window_end_utc):
            from routing.services.weather_client import _grid_key

            # Give route-1 high wind (48 mph -> No Travel with 35,000 lb load) and route-2 calm wind.
            mapping = {}
            for lat, lon in points:
                key = _grid_key(lat, lon)
                is_stormy = abs(lat - 41.2) < 0.15 and abs(lon - (-96.5)) < 0.15
                mapping[key] = {
                    "times": times,
                    "wind_mph": [48.0 if is_stormy else 12.0] * len(times),
                    "gust_mph": [55.0 if is_stormy else 18.0] * len(times),
                    "rain_in_hr": [0.0] * len(times),
                    "snow_in_hr": [0.0] * len(times),
                    "temp_f": [38.0] * len(times),
                    "weather_code": [3] * len(times),
                }
            return mapping

        mock_weather.side_effect = fake_series

        resp = self.client.post(
            "/api/analyze-routes/",
            {
                "origin": "Omaha, NE",
                "destination": "Lincoln, NE",
                "departure_time": dep.isoformat(),
                "load_weight_lbs": 35000,
                "interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()

        # Route 2 should win because Route 1 hits 48 mph + 35,000 lb -> No Travel.
        self.assertEqual(body["recommended_route_id"], "route-2")
        self.assertEqual(len(body["routes"]), 2)
        self.assertEqual(body["heatmap"]["hours"], 49)
        self.assertGreater(len(body["heatmap"]["points"]), 0)

    def test_analyze_routes_rejects_invalid_interval(self):
        dep = datetime.now(timezone.utc).isoformat()
        resp = self.client.post(
            "/api/analyze-routes/",
            {
                "origin": "Omaha, NE",
                "destination": "Lincoln, NE",
                "departure_time": dep,
                "load_weight_lbs": 35000,
                "interval_miles": 15,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    @patch("routing.services.osrm_client._call_osrm")
    def test_fetch_three_routes_discovers_detours_within_distance_limit(self, mock_call):
        from routing.services.osrm_client import fetch_three_routes

        def fake_route(distance_m: float, mid_lat: float, summary: str) -> dict:
            return {
                "distance": distance_m,
                "duration": distance_m / 25.0,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-105.0, 39.7], [-100.5, mid_lat], [-95.9, 41.2]],
                },
                "legs": [{"summary": summary, "steps": []}],
            }

        # Primary returns 1 route; detour waypoints return 2 distinct alternatives.
        mock_call.side_effect = [
            [fake_route(870_000, 40.8, "I-76, I-80")],
            [fake_route(960_000, 39.5, "I-70")],
            [fake_route(950_000, 42.1, "N-2")],
        ]
        routes = fetch_three_routes((39.7392, -104.9903), (41.2565, -95.9345))
        self.assertEqual(len(routes), 3)
        self.assertEqual(routes[0]["name"], "via I-76, I-80")
        self.assertEqual(routes[1]["name"], "via I-70")
        self.assertEqual(routes[2]["name"], "via N-2")

    @patch("routing.services.weather_client._fetch_met_norway_point")
    @patch("routing.services.weather_client._fetch_open_meteo_batch")
    def test_weather_client_falls_back_to_met_norway_on_429(self, mock_om, mock_met):
        from routing.services.weather_client import _OpenMeteoRateLimited, fetch_weather_series_for_points

        now = datetime.now(timezone.utc)
        mock_om.side_effect = _OpenMeteoRateLimited("429")
        mock_met.return_value = {
            "times": [now, now + timedelta(hours=1)],
            "wind_mph": [15.0, 20.0],
            "gust_mph": [22.0, 28.0],
            "rain_in_hr": [0.0, 0.0],
            "snow_in_hr": [0.0, 0.0],
            "temp_f": [45.0, 44.0],
            "weather_code": [0, 0],
        }
        series = fetch_weather_series_for_points(
            [(40.123, -101.456)],
            window_start_utc=now,
            window_end_utc=now + timedelta(hours=12),
        )
        self.assertEqual(len(series), 1)
        mock_met.assert_called_once()
