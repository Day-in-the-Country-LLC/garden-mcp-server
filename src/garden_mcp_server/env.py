"""Environment loading utilities.

Loads variables from a .env file into the process environment. This enables
developers to keep API keys and secrets out of source control while still
configuring the MCP server locally.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values, find_dotenv, load_dotenv


def load_env(dotenv_path: str | Path | None = None) -> Mapping[str, str]:
    """Load environment variables from a .env file if present.

    Args:
        dotenv_path: Optional path to a .env file. If omitted, searches in the
            current working directory following python-dotenv defaults.

    Returns:
        A mapping of variables discovered in the .env file.
    """

    # Decide which path to load, allowing the default resolution when None.
    if dotenv_path is not None:
        path = Path(dotenv_path)
        # Use load_dotenv with explicit path to merge into os.environ.
        load_dotenv(dotenv_path=path, override=False)
        return dotenv_values(dotenv_path=path)

    # Default behavior: search upward from CWD explicitly.
    located = find_dotenv(usecwd=True)
    if located:
        path = Path(located)
        load_dotenv(dotenv_path=path, override=False)
        found = dotenv_values(dotenv_path=path)
        for key, value in found.items():
            if key and (value is not None) and (key not in os.environ):
                os.environ[key] = value
        return found

    # No .env found: do nothing and return empty mapping.
    return {}
