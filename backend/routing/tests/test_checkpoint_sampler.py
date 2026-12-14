"""Unit tests for 10/25/50-mile route checkpoint sampling and ETA interpolation."""

from datetime import datetime, timezone

from django.test import SimpleTestCase

from routing.services.checkpoint_sampler import sample_route_checkpoints, simplify_polyline


class CheckpointSamplerTests(SimpleTestCase):
    def test_samples_expected_intervals_and_etas(self):
        # Straight ~69.1-mile north-south segment (1 degree latitude) over 3600 seconds.
        route = {
            "distance_miles": 70.0,
            "duration_seconds": 3600.0,
            "geometry": {
                "type": "LineString",
                "coordinates": [[-100.0, 40.0], [-100.0, 41.0]],
            },
            "legs": [
                {
                    "steps": [
                        {
                            "duration": 3600.0,
                            "geometry": {
                                "coordinates": [[-100.0, 40.0], [-100.0, 41.0]],
                            },
                        }
                    ]
                }
            ],
        }
        dep = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
        cps_25 = sample_route_checkpoints(route, interval_miles=25, departure_utc=dep)

        # Expect miles: 0.0, 25.0, 50.0, 70.0
        self.assertEqual([cp["mile"] for cp in cps_25], [0.0, 25.0, 50.0, 70.0])
        self.assertTrue(cps_25[0]["is_origin"])
        self.assertTrue(cps_25[-1]["is_destination"])
        self.assertAlmostEqual(cps_25[1]["eta_seconds"], 3600.0 * (25.0 / 70.0), delta=2.0)
        self.assertAlmostEqual(cps_25[-1]["eta_seconds"], 3600.0, delta=1.0)

        cps_10 = sample_route_checkpoints(route, interval_miles=10, departure_utc=dep)
        self.assertEqual([cp["mile"] for cp in cps_10], [0.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0])

        cps_50 = sample_route_checkpoints(route, interval_miles=50, departure_utc=dep)
        self.assertEqual([cp["mile"] for cp in cps_50], [0.0, 50.0, 70.0])

    def test_simplify_polyline_preserves_endpoints(self):
        coords = [[float(i), float(i)] for i in range(1000)]
        simplified = simplify_polyline(coords, max_points=200)
        self.assertEqual(len(simplified), 200)
        self.assertEqual(simplified[0], coords[0])
        self.assertEqual(simplified[-1], coords[-1])
