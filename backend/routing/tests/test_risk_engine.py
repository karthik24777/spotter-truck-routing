"""Unit tests for Spotter weather risk rules, load rules, and route ranking."""

from django.test import SimpleTestCase

from routing.services.risk_engine import (
    RiskLevel,
    classify_rain,
    classify_snow,
    classify_wind,
    evaluate_checkpoint_risk,
    rank_routes,
    summarize_route_risk,
)


class RiskClassificationTests(SimpleTestCase):
    def test_wind_thresholds(self):
        self.assertEqual(classify_wind(24.9), RiskLevel.LOW)
        self.assertEqual(classify_wind(25.0), RiskLevel.MODERATE)
        self.assertEqual(classify_wind(34.9), RiskLevel.MODERATE)
        self.assertEqual(classify_wind(35.0), RiskLevel.HIGH)
        self.assertEqual(classify_wind(44.9), RiskLevel.HIGH)
        self.assertEqual(classify_wind(45.0), RiskLevel.SEVERE)
        self.assertEqual(classify_wind(54.9), RiskLevel.SEVERE)
        self.assertEqual(classify_wind(55.0), RiskLevel.NO_TRAVEL)

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain(0.09), RiskLevel.LOW)
        self.assertEqual(classify_rain(0.10), RiskLevel.MODERATE)
        self.assertEqual(classify_rain(0.24), RiskLevel.MODERATE)
        self.assertEqual(classify_rain(0.25), RiskLevel.HIGH)
        self.assertEqual(classify_rain(0.49), RiskLevel.HIGH)
        self.assertEqual(classify_rain(0.50), RiskLevel.SEVERE)
        self.assertEqual(classify_rain(1.00), RiskLevel.SEVERE)
        self.assertEqual(classify_rain(1.01), RiskLevel.NO_TRAVEL)

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow(0.49), RiskLevel.LOW)
        self.assertEqual(classify_snow(0.50), RiskLevel.MODERATE)
        self.assertEqual(classify_snow(0.99), RiskLevel.MODERATE)
        self.assertEqual(classify_snow(1.00), RiskLevel.HIGH)
        self.assertEqual(classify_snow(1.99), RiskLevel.HIGH)
        self.assertEqual(classify_snow(2.00), RiskLevel.SEVERE)
        self.assertEqual(classify_snow(3.00), RiskLevel.SEVERE)
        self.assertEqual(classify_snow(3.01), RiskLevel.NO_TRAVEL)

    def test_load_weight_rules(self):
        # >=55 mph is No Travel for any load, even empty 0 lb.
        res = evaluate_checkpoint_risk(55.0, 0.0, 0.0, 0.0)
        self.assertEqual(res.level, RiskLevel.NO_TRAVEL)

        # 45-54 mph + <=30,000 lb stays Severe.
        res_light = evaluate_checkpoint_risk(48.0, 0.0, 0.0, 30000.0)
        self.assertEqual(res_light.level, RiskLevel.SEVERE)

        # 45-54 mph + >30,000 lb escalates to No Travel.
        res_med = evaluate_checkpoint_risk(48.0, 0.0, 0.0, 30001.0)
        self.assertEqual(res_med.level, RiskLevel.NO_TRAVEL)
        self.assertIsNotNone(res_med.load_rule_applied)

        # 35-44 mph + <=40,000 lb stays High.
        res_40k = evaluate_checkpoint_risk(38.0, 0.0, 0.0, 40000.0)
        self.assertEqual(res_40k.level, RiskLevel.HIGH)

        # 35-44 mph + >40,000 lb escalates to Severe.
        res_heavy = evaluate_checkpoint_risk(38.0, 0.0, 0.0, 40001.0)
        self.assertEqual(res_heavy.level, RiskLevel.SEVERE)
        self.assertIsNotNone(res_heavy.load_rule_applied)

    def test_combined_max_risk_across_hazards(self):
        # Moderate wind + Severe rain -> overall Severe.
        res = evaluate_checkpoint_risk(26.0, 0.65, 0.0, 20000.0)
        self.assertEqual(res.wind_risk, RiskLevel.MODERATE)
        self.assertEqual(res.rain_risk, RiskLevel.SEVERE)
        self.assertEqual(res.level, RiskLevel.SEVERE)


class RouteRankingTests(SimpleTestCase):
    def _make_route(self, route_id: str, levels: list[RiskLevel], duration_s: float) -> dict:
        miles = [0.0, 25.0, 50.0, 75.0, 100.0]
        cps = [
            {"mile": m, "risk": {"score": int(lvl)}}
            for m, lvl in zip(miles, levels)
        ]
        summary = summarize_route_risk(cps, total_miles=100.0)
        return {
            "id": route_id,
            "name": route_id,
            "duration_seconds": duration_s,
            "distance_miles": 100.0,
            "risk_summary": summary,
        }

    def test_prefers_fewest_severe_miles_over_travel_time(self):
        fast_severe = self._make_route(
            "r1",
            [RiskLevel.LOW, RiskLevel.SEVERE, RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW],
            duration_s=3600,
        )
        slower_clean = self._make_route(
            "r2",
            [RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW],
            duration_s=5400,
        )
        ranked = rank_routes([fast_severe, slower_clean])
        self.assertEqual(ranked[0]["id"], "r2")
        self.assertTrue(ranked[0]["is_recommended"])

    def test_tie_breaks_by_high_miles_avg_risk_and_duration(self):
        more_high = self._make_route(
            "r_high",
            [RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.HIGH, RiskLevel.LOW, RiskLevel.LOW],
            duration_s=3000,
        )
        less_high_higher_avg = self._make_route(
            "r_mod",
            [RiskLevel.MODERATE, RiskLevel.HIGH, RiskLevel.MODERATE, RiskLevel.MODERATE, RiskLevel.LOW],
            duration_s=3000,
        )
        clean_slow = self._make_route(
            "r_clean_slow",
            [RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW],
            duration_s=4000,
        )
        clean_fast = self._make_route(
            "r_clean_fast",
            [RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW],
            duration_s=3500,
        )
        ranked = rank_routes([more_high, less_high_higher_avg, clean_slow, clean_fast])
        self.assertEqual([r["id"] for r in ranked], ["r_clean_fast", "r_clean_slow", "r_mod", "r_high"])
