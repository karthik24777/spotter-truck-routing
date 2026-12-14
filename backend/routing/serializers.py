"""DRF serializers for route analysis requests."""

from __future__ import annotations

from datetime import datetime, timezone

from rest_framework import serializers

from .services.checkpoint_sampler import ALLOWED_INTERVALS


class AnalyzeRoutesSerializer(serializers.Serializer):
    """Validate truck routing, departure time, load weight, and sampling interval."""

    origin = serializers.CharField(max_length=255, trim_whitespace=True)
    origin_lat = serializers.FloatField(required=False, allow_null=True, min_value=-90.0, max_value=90.0)
    origin_lon = serializers.FloatField(required=False, allow_null=True, min_value=-180.0, max_value=180.0)

    destination = serializers.CharField(max_length=255, trim_whitespace=True)
    destination_lat = serializers.FloatField(required=False, allow_null=True, min_value=-90.0, max_value=90.0)
    destination_lon = serializers.FloatField(required=False, allow_null=True, min_value=-180.0, max_value=180.0)

    departure_time = serializers.DateTimeField()
    load_weight_lbs = serializers.FloatField(min_value=0.0, max_value=200000.0)
    interval_miles = serializers.ChoiceField(choices=ALLOWED_INTERVALS, default=25)

    def validate_departure_time(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
