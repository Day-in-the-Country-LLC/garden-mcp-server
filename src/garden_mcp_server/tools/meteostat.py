"""Meteostat-based historical station observations.

Uses the `meteostat` Python client to fetch daily observations for a given
location and date range. Coordinates are resolved via the Open‑Meteo geocoder
in `weather.WeatherClient` for consistency.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

import pandas as pd

try:  # The meteostat package provides station and query utilities.
    from meteostat import Daily, Point
except Exception as exc:  # pragma: no cover - handled at runtime if missing
    raise SystemExit(
        "meteostat is required. Install with: uv pip install meteostat"
    ) from exc

from .weather import WeatherClient


def meteostat_history(
    location: str,
    start_date: str,
    end_date: str,
    fields: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch daily historical observations from Meteostat for a location.

    Args:
        location: Human-readable location to geocode.
        start_date: YYYY-MM-DD inclusive.
        end_date: YYYY-MM-DD inclusive.
        fields: Optional list of columns to include. Common fields include
            `tavg`, `tmin`, `tmax`, `prcp`, `snow`, `wspd`, `pres`, `tsun`.

    Returns:
        Dict including `location`, `coordinates`, and `days` normalized as
        a list of per-day dicts.
    """

    # Validate date inputs and requested fields for clearer errors.
    iso_pat = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    if not (iso_pat.match(start_date) and iso_pat.match(end_date)):
        raise ValueError(
            "Dates must be in YYYY-MM-DD format (e.g., 2024-04-12)."
        )
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if start > end:
        raise ValueError("start_date must be on or before end_date.")

    allowed_fields = {
        # Temperature
        "tavg",
        "tmin",
        "tmax",
        # Precipitation and snow
        "prcp",
        "snow",
        # Wind and pressure
        "wdir",
        "wspd",
        "wpgt",
        "pres",
        # Sunshine duration
        "tsun",
    }
    if fields is not None:
        invalid = [f for f in fields if f not in allowed_fields]
        if invalid:
            raise ValueError(
                f"Unknown Meteostat field(s): {', '.join(invalid)}."
            )

    # Geocode to coordinates using our existing client for consistency.
    w = WeatherClient()
    coords, meta = w.geocode(location)

    # Prepare Meteostat query objects.
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    point = Point(coords.latitude, coords.longitude)

    # Fetch daily observations into a DataFrame.
    df: pd.DataFrame = Daily(point, start, end).fetch()

    # Reset index to get a date column for serialization.
    if not df.empty:
        df = df.reset_index()  # index is a Timestamp
        df["date"] = df["time"].dt.date.astype(str)
    else:
        # Ensure empty but well-formed structure.
        df = pd.DataFrame({"date": []})

    # Choose fields to expose.
    default_fields = ["tavg", "tmin", "tmax", "prcp"]
    cols = ["date"] + (fields or default_fields)
    present_cols = [c for c in cols if c in df.columns]

    # Convert to list of dict rows.
    days: list[dict[str, Any]] = df[present_cols].to_dict(orient="records")

    return {
        "location": meta,
        "coordinates": {"latitude": coords.latitude, "longitude": coords.longitude},
        "days": days,
        "fields": present_cols,
    }
