from __future__ import annotations

import os
from pathlib import Path

from garden_mcp_server.env import load_env


def test_load_env_from_explicit_path(tmp_path: Path, monkeypatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("GARDEN_WEATHER_API_KEY=abc123\nEMPTY=\n")

    # Ensure variables are not present initially.
    for key in ("GARDEN_WEATHER_API_KEY", "EMPTY"):
        if key in os.environ:
            monkeypatch.delenv(key, raising=False)

    found = load_env(env_file)
    assert found.get("GARDEN_WEATHER_API_KEY") == "abc123"
    # EMPTY should be present as empty string in values mapping but not exported.
    assert "GARDEN_WEATHER_API_KEY" in os.environ
    assert os.environ["GARDEN_WEATHER_API_KEY"] == "abc123"


def test_load_env_default_search(tmp_path: Path, monkeypatch) -> None:
    # Create a child dir with a .env and chdir into it.
    env_file = tmp_path / ".env"
    env_file.write_text("GARDEN_SEARCH_PROXY=proxy://local\n")
    cwd = os.getcwd()
    try:
        os.chdir(tmp_path)
        monkeypatch.delenv("GARDEN_SEARCH_PROXY", raising=False)
        found = load_env()
        assert found.get("GARDEN_SEARCH_PROXY") == "proxy://local"
        assert os.environ.get("GARDEN_SEARCH_PROXY") == "proxy://local"
    finally:
        os.chdir(cwd)

