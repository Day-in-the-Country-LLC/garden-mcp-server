from __future__ import annotations

import pandas as pd
import pytest


def test_meteostat_history_monkeypatched(monkeypatch: pytest.MonkeyPatch) -> None:
    # Monkeypatch WeatherClient to avoid network geocoding.
    from garden_mcp_server.tools import meteostat as m
    from garden_mcp_server.tools.weather import Coordinates

    class FakeWC:
        def geocode(self, location: str):  # pragma: no cover - trivial
            return Coordinates(12.34, 56.78), {"name": location}

    class FakeDaily:
        def __init__(self, point, start, end):  # pragma: no cover - trivial
            self.point = point
            self.start = start
            self.end = end

        def fetch(self):
            # Construct a minimal DataFrame similar to meteostat output
            df = pd.DataFrame(
                {
                    "time": pd.to_datetime(["2024-01-01", "2024-01-02"]),
                    "tavg": [5.0, 6.5],
                    "tmin": [1.0, 2.0],
                    "tmax": [9.0, 11.0],
                    "prcp": [0.0, 1.2],
                }
            )
            df = df.set_index("time")
            return df

    class FakePoint:
        def __init__(self, lat, lon):  # pragma: no cover - trivial
            self.lat = lat
            self.lon = lon

    monkeypatch.setattr(m, "WeatherClient", FakeWC)
    monkeypatch.setattr(m, "Daily", FakeDaily)
    monkeypatch.setattr(m, "Point", FakePoint)

    out = m.meteostat_history("Somewhere", "2024-01-01", "2024-01-02")
    assert out["location"]["name"] == "Somewhere"
    assert len(out["days"]) == 2
    assert set(out["fields"]).issuperset({"date", "tavg", "tmin", "tmax", "prcp"})


def test_meteostat_validation_errors() -> None:
    from garden_mcp_server.tools.meteostat import meteostat_history

    # Bad date format
    try:
        meteostat_history("X", "20240101", "2024-01-01")
        raise AssertionError("Expected ValueError for bad date format")
    except ValueError:
        pass

    # Start after end
    try:
        meteostat_history("X", "2024-01-02", "2024-01-01")
        raise AssertionError("Expected ValueError for reversed dates")
    except ValueError:
        pass

    # Invalid field
    try:
        meteostat_history("X", "2024-01-01", "2024-01-02", fields=["bogus"])
        raise AssertionError("Expected ValueError for invalid field")
    except ValueError:
        pass
