"""Batch weather forecast client powered by Open-Meteo."""

from __future__ import annotations

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

import requests
from django.core.cache import cache

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
MET_NORWAY_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
USER_AGENT = "SpotterWeatherTruckRouting/1.0 https://github.com/karthik24777/spotter-truck-routing"
MAX_LOCATIONS_PER_BATCH = 35
GRID_PRECISION_DEG = 0.30
CM_TO_INCHES = 1.0 / 2.54
MS_TO_MPH = 2.23693629
MM_TO_INCHES = 1.0 / 25.4

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": USER_AGENT})


class WeatherServiceError(Exception):
    """Raised when weather forecast data cannot be fetched or departure is out of range."""


class _OpenMeteoRateLimited(Exception):
    """Internal signal to fall back to MET Norway when Open-Meteo returns HTTP 429."""


def _parse_hourly_times(time_strings: list[str]) -> list[datetime]:
    return [
        datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
        for ts in time_strings
    ]


def _normalize_snow_series(values: list[float | None], unit: str) -> list[float]:
    factor = CM_TO_INCHES if unit.lower().startswith("cm") else 1.0
    return [max(0.0, float(v or 0.0) * factor) for v in values]


def _fetch_open_meteo_batch(
    coords: list[tuple[float, float]],
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    """Fetch hourly forecast arrays for up to MAX_LOCATIONS_PER_BATCH coordinates."""
    if not coords:
        return []

    lat_str = ",".join(f"{lat:.4f}" for lat, _ in coords)
    lon_str = ",".join(f"{lon:.4f}" for _, lon in coords)

    params = {
        "latitude": lat_str,
        "longitude": lon_str,
        "hourly": "wind_speed_10m,wind_gusts_10m,rain,snowfall,temperature_2m,weather_code",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "temperature_unit": "fahrenheit",
        "timezone": "GMT",
        "start_date": start_date,
        "end_date": end_date,
    }
    resp: requests.Response | None = None
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = _SESSION.get(OPEN_METEO_URL, params=params, timeout=20)
            if resp.status_code == 429:
                if attempt == 0:
                    retry_after = min(1.5, float(resp.headers.get("Retry-After", "1.0") or 1.0))
                    time.sleep(retry_after)
                    continue
                raise _OpenMeteoRateLimited("Open-Meteo returned 429 Too Many Requests")
            if resp.status_code == 400:
                detail = ""
                try:
                    detail = resp.json().get("reason", "")
                except ValueError:
                    pass
                raise WeatherServiceError(
                    detail or "Selected departure date/time is outside Open-Meteo's forecast range."
                )
            resp.raise_for_status()
            break
        except (WeatherServiceError, _OpenMeteoRateLimited):
            raise
        except requests.RequestException as exc:
            last_exc = exc
            if attempt == 0:
                time.sleep(0.3)
                continue
            raise last_exc

    assert resp is not None
    payload = resp.json()

    # Open-Meteo returns an object for 1 location, and a list of objects for 2+ locations.
    items = payload if isinstance(payload, list) else [payload]
    parsed: list[dict[str, Any]] = []
    for item in items:
        hourly = item.get("hourly") or {}
        units = item.get("hourly_units") or {}
        times = _parse_hourly_times(hourly.get("time", []))
        snow_unit = str(units.get("snowfall", "inch"))

        parsed.append(
            {
                "times": times,
                "wind_mph": [max(0.0, float(v or 0.0)) for v in hourly.get("wind_speed_10m", [])],
                "gust_mph": [max(0.0, float(v or 0.0)) for v in hourly.get("wind_gusts_10m", [])],
                "rain_in_hr": [max(0.0, float(v or 0.0)) for v in hourly.get("rain", [])],
                "snow_in_hr": _normalize_snow_series(hourly.get("snowfall", []), snow_unit),
                "temp_f": [float(v) if v is not None else 50.0 for v in hourly.get("temperature_2m", [])],
                "weather_code": [int(v or 0) for v in hourly.get("weather_code", [])],
            }
        )
    return parsed


def _fetch_met_norway_point(coord: tuple[float, float]) -> dict[str, Any]:
    """Fallback weather fetcher using MET Norway locationforecast/2.0 when Open-Meteo rate-limits."""
    lat, lon = coord
    resp = _SESSION.get(
        MET_NORWAY_URL,
        params={"lat": f"{lat:.4f}", "lon": f"{lon:.4f}"},
        timeout=15,
    )
    resp.raise_for_status()
    timeseries = resp.json().get("properties", {}).get("timeseries", [])

    times: list[datetime] = []
    wind_mph: list[float] = []
    gust_mph: list[float] = []
    rain_in_hr: list[float] = []
    snow_in_hr: list[float] = []
    temp_f: list[float] = []
    weather_code: list[int] = []

    for entry in timeseries:
        ts_str = entry.get("time")
        if not ts_str:
            continue
        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).astimezone(timezone.utc)
        data = entry.get("data") or {}
        instant = (data.get("instant") or {}).get("details") or {}

        temp_c = float(instant.get("air_temperature", 10.0))
        wind_ms = max(0.0, float(instant.get("wind_speed", 0.0)))
        gust_ms = max(wind_ms, float(instant.get("wind_speed_of_gust", wind_ms * 1.25)))

        next_1h = data.get("next_1_hours") or {}
        next_6h = data.get("next_6_hours") or {}
        if next_1h:
            precip_mm = max(0.0, float((next_1h.get("details") or {}).get("precipitation_amount", 0.0)))
            symbol = str((next_1h.get("summary") or {}).get("symbol_code", "")).lower()
        elif next_6h:
            precip_mm = max(0.0, float((next_6h.get("details") or {}).get("precipitation_amount", 0.0))) / 6.0
            symbol = str((next_6h.get("summary") or {}).get("symbol_code", "")).lower()
        else:
            precip_mm = 0.0
            symbol = ""

        precip_in = precip_mm * MM_TO_INCHES
        is_snow = ("snow" in symbol) or ("sleet" in symbol and temp_c <= 1.0) or (temp_c <= 0.0 and precip_in > 0.0)

        times.append(dt)
        wind_mph.append(round(wind_ms * MS_TO_MPH, 2))
        gust_mph.append(round(gust_ms * MS_TO_MPH, 2))
        rain_in_hr.append(0.0 if is_snow else round(precip_in, 3))
        snow_in_hr.append(round(precip_in * 10.0, 3) if is_snow else 0.0)
        temp_f.append(round(temp_c * 9.0 / 5.0 + 32.0, 1))
        weather_code.append(0)

    return {
        "times": times,
        "wind_mph": wind_mph,
        "gust_mph": gust_mph,
        "rain_in_hr": rain_in_hr,
        "snow_in_hr": snow_in_hr,
        "temp_f": temp_f,
        "weather_code": weather_code,
    }


def _grid_key(lat: float, lon: float, precision_deg: float = GRID_PRECISION_DEG) -> tuple[float, float]:
    return (
        round(round(lat / precision_deg) * precision_deg, 4),
        round(round(lon / precision_deg) * precision_deg, 4),
    )


def fetch_weather_series_for_points(
    points: list[tuple[float, float]],
    window_start_utc: datetime,
    window_end_utc: datetime,
) -> dict[tuple[float, float], dict[str, Any]]:
    """Fetch and cache hourly weather series keyed by snapped (lat, lon) grid coordinates."""
    now_utc = datetime.now(timezone.utc)
    if window_start_utc < now_utc - timedelta(days=5):
        raise WeatherServiceError(
            "Departure time is too far in the past for forecast weather (limit: 5 days back)."
        )
    if window_end_utc > now_utc + timedelta(days=15):
        raise WeatherServiceError(
            "Trip/forecast window extends beyond Open-Meteo's 15-day forecast horizon."
        )

    start_date = (window_start_utc - timedelta(hours=1)).date().isoformat()
    end_date = (window_end_utc + timedelta(hours=2)).date().isoformat()

    unique_keys = list(dict.fromkeys(_grid_key(lat, lon) for lat, lon in points))
    results: dict[tuple[float, float], dict[str, Any]] = {}
    missing: list[tuple[float, float]] = []

    for key in unique_keys:
        cache_key = "wx:" + hashlib.sha256(
            f"{key[0]}:{key[1]}:{start_date}:{end_date}".encode()
        ).hexdigest()
        cached = cache.get(cache_key)
        if cached is not None:
            results[key] = cached
        else:
            missing.append(key)

    if missing:
        batches = [
            missing[i : i + MAX_LOCATIONS_PER_BATCH]
            for i in range(0, len(missing), MAX_LOCATIONS_PER_BATCH)
        ]
        fallback_keys: list[tuple[float, float]] = []
        try:
            for batch in batches:
                try:
                    series_list = _fetch_open_meteo_batch(batch, start_date, end_date)
                except _OpenMeteoRateLimited:
                    fallback_keys.extend(batch)
                    continue
                for key, series in zip(batch, series_list):
                    results[key] = series
                    cache_key = "wx:" + hashlib.sha256(
                        f"{key[0]}:{key[1]}:{start_date}:{end_date}".encode()
                    ).hexdigest()
                    cache.set(cache_key, series, timeout=900)

            if fallback_keys:
                with ThreadPoolExecutor(max_workers=5) as pool:
                    fut_map = [(key, pool.submit(_fetch_met_norway_point, key)) for key in fallback_keys]
                    for key, fut in fut_map:
                        series = fut.result(timeout=20)
                        results[key] = series
                        cache_key = "wx:" + hashlib.sha256(
                            f"{key[0]}:{key[1]}:{start_date}:{end_date}".encode()
                        ).hexdigest()
                        cache.set(cache_key, series, timeout=900)
        except WeatherServiceError:
            raise
        except requests.RequestException as exc:
            raise WeatherServiceError(f"Weather API error: {exc}") from exc
        except Exception as exc:
            raise WeatherServiceError(f"Failed to retrieve weather forecasts: {exc}") from exc

    return results


def sample_weather_at_time(
    series_map: dict[tuple[float, float], dict[str, Any]],
    lat: float,
    lon: float,
    target_utc: datetime,
) -> dict[str, Any]:
    """Linearly interpolate hourly Open-Meteo weather values at an exact UTC timestamp."""
    key = _grid_key(lat, lon)
    series = series_map.get(key)
    if not series or not series.get("times"):
        return {
            "wind_mph": 0.0,
            "gust_mph": 0.0,
            "rain_in_hr": 0.0,
            "snow_in_hr": 0.0,
            "temp_f": 55.0,
            "weather_code": 0,
        }

    times: list[datetime] = series["times"]
    if target_utc <= times[0]:
        idx, frac = 0, 0.0
    elif target_utc >= times[-1]:
        idx, frac = len(times) - 1, 0.0
    else:
        total_hours = (target_utc - times[0]).total_seconds() / 3600.0
        idx = min(int(total_hours), len(times) - 2)
        frac = max(0.0, min(1.0, total_hours - idx))

    next_idx = min(idx + 1, len(times) - 1)

    def lerp(field: str) -> float:
        vals = series[field]
        return float(vals[idx]) + (float(vals[next_idx]) - float(vals[idx])) * frac

    return {
        "wind_mph": round(lerp("wind_mph"), 1),
        "gust_mph": round(lerp("gust_mph"), 1),
        "rain_in_hr": round(lerp("rain_in_hr"), 2),
        "snow_in_hr": round(lerp("snow_in_hr"), 2),
        "temp_f": round(lerp("temp_f"), 1),
        "weather_code": int(series["weather_code"][round(idx + frac)]),
    }
