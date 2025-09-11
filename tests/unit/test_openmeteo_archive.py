from __future__ import annotations

from typing import Any

import httpx
import respx

from garden_mcp_server.tools.weather import WeatherClient, _structure_archive_daily


def test_structure_archive_daily_normalizes_any_fields() -> None:
    raw: dict[str, Any] = {
        "daily": {
            "time": ["2024-01-01", "2024-01-02"],
            "temperature_2m_max": [8.0, 9.5],
            "temperature_2m_min": [-1.0, 0.0],
            "precipitation_sum": [2.1, 0.0],
        }
    }
    days = _structure_archive_daily(raw)
    assert days == [
        {
            "date": "2024-01-01",
            "temperature_2m_max": 8.0,
            "temperature_2m_min": -1.0,
            "precipitation_sum": 2.1,
        },
        {
            "date": "2024-01-02",
            "temperature_2m_max": 9.5,
            "temperature_2m_min": 0.0,
            "precipitation_sum": 0.0,
        },
    ]


@respx.mock
def test_open_meteo_archive_client_flow() -> None:
    # Mock geocoding
    respx.get("https://geocoding-api.open-meteo.com/v1/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "name": "Garden City",
                        "latitude": 1.23,
                        "longitude": 4.56,
                        "country": "X",
                        "admin1": "Y",
                    }
                ]
            },
        )
    )

    # Mock archive endpoint
    respx.get("https://archive-api.open-meteo.com/v1/era5").mock(
        return_value=httpx.Response(
            200,
            json={
                "daily": {
                    "time": ["2024-01-01"],
                    "temperature_2m_max": [10.0],
                    "temperature_2m_min": [2.0],
                    "precipitation_sum": [1.2],
                }
            },
        )
    )

    w = WeatherClient()
    coords, meta = w.geocode("Garden City")
    assert meta["name"] == "Garden City"
    raw = w.archive_daily(coords, start_date="2024-01-01", end_date="2024-01-01")
    assert "daily" in raw


def test_open_meteo_archive_validation_errors() -> None:
    from garden_mcp_server.tools.weather import WeatherClient
    w = WeatherClient()

    # Bad date format
    try:
        w.archive_daily(
            coords=type("C", (), {"latitude": 0.0, "longitude": 0.0})(),
            start_date="20240101",
            end_date="2024-01-01",
        )
        raise AssertionError("Expected ValueError for bad date format")
    except ValueError:
        pass

    # Start after end
    try:
        w.archive_daily(
            coords=type("C", (), {"latitude": 0.0, "longitude": 0.0})(),
            start_date="2024-01-02",
            end_date="2024-01-01",
        )
        raise AssertionError("Expected ValueError for reversed dates")
    except ValueError:
        pass

    # Invalid var name
    try:
        w.archive_daily(
            coords=type("C", (), {"latitude": 0.0, "longitude": 0.0})(),
            start_date="2024-01-01",
            end_date="2024-01-02",
            daily_vars=["temperature_2m_max", "bad-var!"],
        )
        raise AssertionError("Expected ValueError for invalid var name")
    except ValueError:
        pass
