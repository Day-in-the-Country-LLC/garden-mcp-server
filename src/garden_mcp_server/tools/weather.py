"""Weather tools backed by Open‑Meteo APIs.

This module provides a small client and a convenience function that fetches a
short daily forecast for a human-readable location using Open‑Meteo's free
geocoding and forecast endpoints.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx


@dataclass(frozen=True)
class Coordinates:
    """Geographic coordinates."""

    latitude: float
    longitude: float


class WeatherClient:
    """Minimal Open‑Meteo client for geocoding and forecasts.

    Uses httpx for HTTP requests. Callers may pass a custom client (e.g., for
    testing) via the constructor.
    """

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=15.0)

    def geocode(self, location: str) -> tuple[Coordinates, dict[str, Any]]:
        """Resolve a location string to coordinates.

        Args:
            location: Human-readable location (e.g., "Portland, OR" or "Paris").

        Returns:
            A pair of (Coordinates, metadata dict about the place).
        """

        # Open‑Meteo geocoding API; no API key required.
        url = "https://geocoding-api.open-meteo.com/v1/search"
        params = {"name": location, "count": 1, "language": "en", "format": "json"}
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

        results = data.get("results") or []
        if not results:
            raise ValueError(f"Could not geocode location: {location}")

        top = results[0]
        coords = Coordinates(latitude=float(top["latitude"]), longitude=float(top["longitude"]))
        meta = {
            "name": top.get("name"),
            "admin1": top.get("admin1"),
            "country": top.get("country"),
        }
        return coords, meta

    def forecast_daily(self, coords: Coordinates, days: int = 3) -> dict[str, Any]:
        """Fetch a simple daily forecast for given coordinates.

        Args:
            coords: Latitude/longitude.
            days: Number of days (1–16).

        Returns:
            Raw JSON payload from Open‑Meteo's forecast endpoint.
        """

        days = max(1, min(int(days), 16))
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": coords.latitude,
            "longitude": coords.longitude,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": days,
        }
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()

    def archive_daily(
        self,
        coords: Coordinates,
        start_date: str,
        end_date: str,
        daily_vars: list[str] | None = None,
    ) -> dict[str, Any]:
        """Fetch a daily historical (ERA5) archive for given coordinates.

        Args:
            coords: Latitude/longitude.
            start_date: Inclusive start date (YYYY-MM-DD).
            end_date: Inclusive end date (YYYY-MM-DD).
            daily_vars: List of daily variables. If omitted, a sensible default
                set is used: temperature max/min and precipitation sum.

        Returns:
            Raw JSON payload from Open‑Meteo's archive endpoint.
        """

        # Validate date inputs for clearer errors
        # Strict format check first for clearer error messages.
        iso_pat = re.compile(r"^\d{4}-\d{2}-\d{2}$")
        if not (iso_pat.match(start_date) and iso_pat.match(end_date)):
            raise ValueError(
                "Dates must be in YYYY-MM-DD format (e.g., 2024-04-12)."
            )
        # Parse and check ordering.
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        if start > end:
            raise ValueError("start_date must be on or before end_date.")

        default_vars = [
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
        ]
        variables = daily_vars or default_vars
        # Basic sanity check on variable names for readability
        for v in variables:
            if not v or any(c for c in v if not (c.isalnum() or c in {"_"})):
                raise ValueError(
                    "daily_vars contains an invalid variable name (e.g., 'temperature_2m_max')."
                )
        vars_param = ",".join(variables)

        url = "https://archive-api.open-meteo.com/v1/era5"
        params = {
            "latitude": coords.latitude,
            "longitude": coords.longitude,
            "start_date": start_date,
            "end_date": end_date,
            "daily": vars_param,
            "timezone": "auto",
        }
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


def _structure_daily_forecast(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert Open‑Meteo daily arrays into per-day dicts.

    The API returns parallel arrays for each field under `daily`. This helper
    normalizes them into a friendlier list of dicts.
    """

    daily = raw.get("daily") or {}
    times = daily.get("time") or []
    tmax = daily.get("temperature_2m_max") or []
    tmin = daily.get("temperature_2m_min") or []
    precip = daily.get("precipitation_probability_max") or []

    out: list[dict[str, Any]] = []
    for i, day in enumerate(times):
        out.append(
            {
                "date": day,
                "temp_max_c": tmax[i] if i < len(tmax) else None,
                "temp_min_c": tmin[i] if i < len(tmin) else None,
                "precip_prob_percent": precip[i] if i < len(precip) else None,
            }
        )
    return out


def _structure_archive_daily(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize Open‑Meteo archive `daily` arrays to per-day dicts.

    This is similar to the forecast structuring but supports arbitrary daily
    variable sets. All fields found under `daily` (except `time`) are included.
    """

    daily = raw.get("daily") or {}
    times = daily.get("time") or []

    # Prepare output entries for each day.
    out: list[dict[str, Any]] = [{"date": d} for d in times]

    # Attach all daily arrays by index, ignoring the time field itself.
    for key, values in daily.items():
        if key == "time":
            continue
        for i, _ in enumerate(times):
            out[i][key] = values[i] if i < len(values) else None

    return out


def get_weather_forecast(location: str, days: int = 3) -> dict[str, Any]:
    """High-level weather forecast tool.

    This convenience function geocodes the location and fetches a daily
    forecast, returning a small, structured summary suitable for tool output.

    Args:
        location: Human-readable location name.
        days: Number of days to include (1–16).

    Returns:
        A dict with `location`, `coordinates`, and `days` entries.
    """

    client = WeatherClient()
    coords, meta = client.geocode(location)
    raw = client.forecast_daily(coords, days=days)
    return {
        "location": meta,
        "coordinates": {"latitude": coords.latitude, "longitude": coords.longitude},
        "days": _structure_daily_forecast(raw),
    }


def get_weather_archive(
    location: str,
    start_date: str,
    end_date: str,
    daily_vars: list[str] | None = None,
) -> dict[str, Any]:
    """High-level historical archive tool using Open‑Meteo ERA5 data.

    Args:
        location: Human-readable location name.
        start_date: Inclusive start date (YYYY-MM-DD).
        end_date: Inclusive end date (YYYY-MM-DD).
        daily_vars: Optional list of daily variables to include. Defaults to
            temperature max/min and precipitation sum.

    Returns:
        A dict with `location`, `coordinates`, and `days` entries.
    """

    client = WeatherClient()
    coords, meta = client.geocode(location)
    raw = client.archive_daily(
        coords, start_date=start_date, end_date=end_date, daily_vars=daily_vars
    )
    return {
        "location": meta,
        "coordinates": {"latitude": coords.latitude, "longitude": coords.longitude},
        "days": _structure_archive_daily(raw),
    }
