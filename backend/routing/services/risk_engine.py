"""Weather and load-weight risk classification and route recommendation engine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Iterable


class RiskLevel(IntEnum):
    """Ordered checkpoint risk levels matching the Spotter specification."""

    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5

    @property
    def label(self) -> str:
        return _RISK_LABELS[self]

    @property
    def slug(self) -> str:
        return _RISK_SLUGS[self]


_RISK_LABELS = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
}

_RISK_SLUGS = {
    RiskLevel.LOW: "low",
    RiskLevel.MODERATE: "moderate",
    RiskLevel.HIGH: "high",
    RiskLevel.SEVERE: "severe",
    RiskLevel.NO_TRAVEL: "no_travel",
}


@dataclass(frozen=True)
class CheckpointRisk:
    """Detailed risk assessment for a single weather observation and load weight."""

    level: RiskLevel
    wind_risk: RiskLevel
    rain_risk: RiskLevel
    snow_risk: RiskLevel
    load_rule_applied: str | None
    reasons: list[str]

    def to_dict(self) -> dict:
        return {
            "level": self.level.label,
            "slug": self.level.slug,
            "score": int(self.level),
            "wind_risk": self.wind_risk.label,
            "rain_risk": self.rain_risk.label,
            "snow_risk": self.snow_risk.label,
            "load_rule_applied": self.load_rule_applied,
            "reasons": self.reasons,
        }


def classify_wind(wind_mph: float) -> RiskLevel:
    """Classify wind speed (mph): <25 Low, 25-34 Mod, 35-44 High, 45-54 Severe, >=55 No Travel."""
    if wind_mph >= 55.0:
        return RiskLevel.NO_TRAVEL
    if wind_mph >= 45.0:
        return RiskLevel.SEVERE
    if wind_mph >= 35.0:
        return RiskLevel.HIGH
    if wind_mph >= 25.0:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_rain(rain_in_hr: float) -> RiskLevel:
    """Classify rain (in/hr): <0.10 Low, 0.10-0.25 Mod, 0.25-0.50 High, 0.50-1.00 Severe, >1.00 No Travel."""
    if rain_in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if rain_in_hr >= 0.50:
        return RiskLevel.SEVERE
    if rain_in_hr >= 0.25:
        return RiskLevel.HIGH
    if rain_in_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_snow(snow_in_hr: float) -> RiskLevel:
    """Classify snow (in/hr): <0.5 Low, 0.5-1.0 Mod, 1.0-2.0 High, 2.0-3.0 Severe, >3.0 No Travel."""
    if snow_in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if snow_in_hr >= 2.0:
        return RiskLevel.SEVERE
    if snow_in_hr >= 1.0:
        return RiskLevel.HIGH
    if snow_in_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def evaluate_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lbs: float,
) -> CheckpointRisk:
    """Evaluate combined checkpoint risk from weather metrics and truck load weight."""
    wind_val = max(0.0, float(wind_mph))
    rain_val = max(0.0, float(rain_in_hr))
    snow_val = max(0.0, float(snow_in_hr))
    weight_val = max(0.0, float(load_weight_lbs))

    base_wind_risk = classify_wind(wind_val)
    rain_risk = classify_rain(rain_val)
    snow_risk = classify_snow(snow_val)

    wind_risk = base_wind_risk
    load_rule_applied: str | None = None

    # Apply Spotter load rules in descending severity order.
    if wind_val >= 55.0:
        wind_risk = RiskLevel.NO_TRAVEL
        load_rule_applied = "Wind >= 55 mph -> No Travel for any load"
    elif 45.0 <= wind_val < 55.0 and weight_val > 30000.0:
        wind_risk = RiskLevel.NO_TRAVEL
        load_rule_applied = (
            f"Wind {wind_val:.1f} mph (45-54) + load {weight_val:,.0f} lb (>30,000 lb) -> No Travel"
        )
    elif 35.0 <= wind_val < 45.0 and weight_val > 40000.0:
        wind_risk = RiskLevel.SEVERE
        load_rule_applied = (
            f"Wind {wind_val:.1f} mph (35-44) + load {weight_val:,.0f} lb (>40,000 lb) -> Severe"
        )

    overall = max(wind_risk, rain_risk, snow_risk)

    reasons: list[str] = []
    if load_rule_applied and wind_risk >= overall:
        reasons.append(load_rule_applied)
    elif wind_risk > RiskLevel.LOW:
        reasons.append(f"Wind {wind_val:.1f} mph -> {wind_risk.label}")

    if rain_risk > RiskLevel.LOW:
        reasons.append(f"Rain {rain_val:.2f} in/hr -> {rain_risk.label}")

    if snow_risk > RiskLevel.LOW:
        reasons.append(f"Snow {snow_val:.2f} in/hr -> {snow_risk.label}")

    if not reasons:
        reasons.append("Clear/favorable conditions within Low thresholds")

    return CheckpointRisk(
        level=overall,
        wind_risk=wind_risk,
        rain_risk=rain_risk,
        snow_risk=snow_risk,
        load_rule_applied=load_rule_applied,
        reasons=reasons,
    )


def compute_segment_weights(checkpoint_miles: Iterable[float]) -> list[float]:
    """Assign each checkpoint a Voronoi distance weight so segment miles sum to total route miles."""
    miles = list(checkpoint_miles)
    n = len(miles)
    if n == 0:
        return []
    if n == 1:
        return [max(0.0, miles[0])]

    weights: list[float] = []
    for idx in range(n):
        if idx == 0:
            span = (miles[1] - miles[0]) / 2.0
        elif idx == n - 1:
            span = (miles[n - 1] - miles[n - 2]) / 2.0
        else:
            span = (miles[idx + 1] - miles[idx - 1]) / 2.0
        weights.append(max(0.0, span))
    return weights


def summarize_route_risk(checkpoints: list[dict], total_miles: float) -> dict:
    """Compute distance-weighted risk breakdown and max risk across a route's checkpoints."""
    if not checkpoints:
        return {
            "no_travel_miles": 0.0,
            "severe_miles": 0.0,
            "high_miles": 0.0,
            "moderate_miles": 0.0,
            "low_miles": round(total_miles, 2),
            "average_risk": 1.0,
            "max_risk_level": RiskLevel.LOW.label,
            "max_risk_slug": RiskLevel.LOW.slug,
            "has_no_travel": False,
        }

    weights = compute_segment_weights(cp["mile"] for cp in checkpoints)
    weight_sum = sum(weights) or 1.0

    # Normalize slightly if total_miles differs from last checkpoint mile due to rounding.
    scale = (total_miles / weight_sum) if total_miles > 0 and weight_sum > 0 else 1.0

    bucket_miles = {level: 0.0 for level in RiskLevel}
    weighted_score_sum = 0.0
    max_level = RiskLevel.LOW

    for cp, raw_w in zip(checkpoints, weights):
        w = raw_w * scale
        score = int(cp["risk"]["score"])
        level = RiskLevel(score)
        bucket_miles[level] += w
        weighted_score_sum += w * score
        if level > max_level:
            max_level = level

    avg_risk = weighted_score_sum / (total_miles if total_miles > 0 else weight_sum)

    return {
        "no_travel_miles": round(bucket_miles[RiskLevel.NO_TRAVEL], 2),
        "severe_miles": round(bucket_miles[RiskLevel.SEVERE], 2),
        "high_miles": round(bucket_miles[RiskLevel.HIGH], 2),
        "moderate_miles": round(bucket_miles[RiskLevel.MODERATE], 2),
        "low_miles": round(bucket_miles[RiskLevel.LOW], 2),
        "average_risk": round(avg_risk, 3),
        "max_risk_level": max_level.label,
        "max_risk_slug": max_level.slug,
        "has_no_travel": bucket_miles[RiskLevel.NO_TRAVEL] > 0.0,
    }


def rank_routes(routes: list[dict]) -> list[dict]:
    """Rank routes per Spotter rules: fewest No Travel, Severe, High miles, lowest avg risk, shortest time."""

    def sort_key(route: dict) -> tuple:
        summary = route["risk_summary"]
        return (
            round(summary["no_travel_miles"], 3),
            round(summary["severe_miles"], 3),
            round(summary["high_miles"], 3),
            round(summary["average_risk"], 4),
            round(route["duration_seconds"], 1),
        )

    ranked = sorted(routes, key=sort_key)
    best = ranked[0] if ranked else None

    for idx, route in enumerate(ranked):
        is_best = idx == 0
        route["rank"] = idx + 1
        route["is_recommended"] = is_best
        route["recommendation_reason"] = _build_recommendation_reason(route, best, ranked, is_best)

    return ranked


def _format_duration_short(seconds: float) -> str:
    total_mins = max(1, round(seconds / 60))
    hours, mins = divmod(total_mins, 60)
    if hours == 0:
        return f"{mins}m"
    return f"{hours}h {mins}m"


def _build_recommendation_reason(
    route: dict,
    best: dict | None,
    ranked: list[dict],
    is_best: bool,
) -> str:
    s = route["risk_summary"]
    duration_str = _format_duration_short(route["duration_seconds"])
    if is_best:
        if s["has_no_travel"]:
            return (
                f"Caution: All routes hit No Travel conditions, but this option minimizes exposure "
                f"({s['no_travel_miles']:.1f} No Travel mi, {s['severe_miles']:.1f} Severe mi, "
                f"{s['average_risk']:.2f} avg risk, {duration_str}). Consider delaying departure."
            )
        if len(ranked) > 1:
            alt = ranked[1]["risk_summary"]
            if alt["no_travel_miles"] > s["no_travel_miles"]:
                return (
                    f"Best route: avoids {alt['no_travel_miles']:.1f} No Travel mi on alternatives "
                    f"({s['severe_miles']:.1f} Severe mi, {s['high_miles']:.1f} High mi, {duration_str})."
                )
            if alt["severe_miles"] > s["severe_miles"]:
                return (
                    f"Best route: fewest Severe miles ({s['severe_miles']:.1f} vs {alt['severe_miles']:.1f} mi) "
                    f"with {s['average_risk']:.2f} avg risk ({duration_str})."
                )
            if alt["high_miles"] > s["high_miles"]:
                return (
                    f"Best route: fewest High-risk miles ({s['high_miles']:.1f} vs {alt['high_miles']:.1f} mi) "
                    f"with {s['average_risk']:.2f} avg risk ({duration_str})."
                )
        return (
            f"Best route: {s['severe_miles']:.1f} Severe mi, {s['high_miles']:.1f} High mi, "
            f"{s['average_risk']:.2f} avg risk, {duration_str} travel time."
        )

    assert best is not None
    bs = best["risk_summary"]
    if s["no_travel_miles"] > bs["no_travel_miles"]:
        return f"+{s['no_travel_miles'] - bs['no_travel_miles']:.1f} No Travel mi vs recommended"
    if s["severe_miles"] > bs["severe_miles"]:
        return f"+{s['severe_miles'] - bs['severe_miles']:.1f} Severe mi vs recommended"
    if s["high_miles"] > bs["high_miles"]:
        return f"+{s['high_miles'] - bs['high_miles']:.1f} High mi vs recommended"
    if s["average_risk"] > bs["average_risk"]:
        return f"Higher average risk ({s['average_risk']:.2f} vs {bs['average_risk']:.2f})"
    extra_mins = max(1, round((route["duration_seconds"] - best["duration_seconds"]) / 60))
    return f"+{extra_mins} min longer travel time at equal weather risk"
