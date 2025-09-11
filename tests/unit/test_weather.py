from __future__ import annotations

from typing import Any

import httpx
import respx

from garden_mcp_server.tools.weather import Coordinates, WeatherClient, _structure_daily_forecast


def test_structure_daily_forecast() -> None:
    raw: dict[str, Any] = {
        "daily": {
            "time": ["2025-01-01", "2025-01-02"],
            "temperature_2m_max": [10.0, 12.0],
            "temperature_2m_min": [2.0, 3.0],
            "precipitation_probability_max": [20, 30],
        }
    }
    days = _structure_daily_forecast(raw)
    assert days == [
        {
            "date": "2025-01-01",
            "temp_max_c": 10.0,
            "temp_min_c": 2.0,
            "precip_prob_percent": 20,
        },
        {
            "date": "2025-01-02",
            "temp_max_c": 12.0,
            "temp_min_c": 3.0,
            "precip_prob_percent": 30,
        },
    ]


@respx.mock
def test_weather_client_end_to_end() -> None:
    """Geocode then forecast via mocked Open‑Meteo endpoints."""

    # Mock geocoding endpoint
    respx.get("https://geocoding-api.open-meteo.com/v1/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "name": "Testville",
                        "latitude": 12.34,
                        "longitude": 56.78,
                        "country": "Testland",
                        "admin1": "Teststate",
                    }
                ]
            },
        )
    )

    # Mock forecast endpoint
    respx.get("https://api.open-meteo.com/v1/forecast").mock(
        return_value=httpx.Response(
            200,
            json={
                "daily": {
                    "time": ["2025-01-01"],
                    "temperature_2m_max": [15.2],
                    "temperature_2m_min": [4.1],
                    "precipitation_probability_max": [40],
                }
            },
        )
    )

    client = WeatherClient()
    coords, meta = client.geocode("Testville")
    assert coords == Coordinates(latitude=12.34, longitude=56.78)
    assert meta["name"] == "Testville"

    raw = client.forecast_daily(coords, days=1)
    assert "daily" in raw and raw["daily"]["time"][0] == "2025-01-01"
