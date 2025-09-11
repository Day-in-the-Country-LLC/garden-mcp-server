"""MCP server entrypoint for garden tools.

This module defines an MCP server using the `fastmcp` package for simplicity.
Each exposed tool delegates to a small, well-tested function in `tools/` to
keep business logic decoupled from the transport/protocol layer.

Run the server over stdio with:

    garden-mcp-server

Your MCP-capable client (IDE/agent) should connect via stdio.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

from .env import load_env
from .tools.fetch import fetch_url_text, fetch_url_text_batch
from .tools.meteostat import meteostat_history
from .tools.planner import plan_bed_layout
from .tools.plant_id import choose_plant_id_key, enrich_plants, identify_plant
from .tools.search import garden_search
from .tools.weather import get_weather_archive, get_weather_forecast

if TYPE_CHECKING:  # Import for type checking only; avoids runtime import cost.
    from fastmcp import FastMCP


def _build_server() -> FastMCP:
    """Create and configure the MCP server instance.

    Returns:
        Configured `FastMCP` server with all tools registered.
    """

    # Fast, friendly MCP server framework.
    try:
        from fastmcp import FastMCP  # type: ignore
    except Exception as exc:  # pragma: no cover - runtime only
        raise SystemExit(
            "fastmcp is required to run the server. Install with: pip install fastmcp"
        ) from exc

    mcp = FastMCP("garden-mcp-server")

    # Weather forecast tool.
    @mcp.tool()
    def tool_get_weather_forecast(location: str, days: int = 3) -> dict[str, Any]:
        """Fetch a daily weather forecast for a location.

        Args:
            location: Location name (e.g., "Portland, OR" or "Paris").
            days: Number of days to retrieve (1–16; default 3).

        Returns:
            Structured forecast including geocoded coordinates and per-day values.
        """

        return get_weather_forecast(location=location, days=days)

    # Garden web search tool.
    @mcp.tool()
    def tool_garden_search(
        query: str,
        max_results: int = 5,
        allowed_domains: list[str] | None = None,
        unique_hosts: bool = False,
    ) -> list[dict[str, str]]:
        """Search the web for gardening-specific queries.

        Args:
            query: Search query phrased as a gardening question.
            max_results: Maximum number of results to return.
            allowed_domains: Optional domain allowlist to filter results.
            unique_hosts: If True, return only one result per hostname.

        Returns:
            A list of results with title, url, and snippet.
        """

        return garden_search(
            query=query,
            max_results=max_results,
            allowed_domains=allowed_domains,
            unique_hosts=unique_hosts,
        )

    # Bed layout planner tool.
    @mcp.tool()
    def tool_plan_bed_layout(
        bed_length_m: float,
        bed_width_m: float,
        plants: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Compute a simple grid-based bed layout for given plants.

        Args:
            bed_length_m: Bed length in meters.
            bed_width_m: Bed width in meters.
            plants: List of plants with spacing info, e.g.::

                {"name": "tomato", "spacing_cm": 45, "row_spacing_cm": 60}

        Returns:
            A plan describing counts and grid coordinates per plant type.
        """

        return plan_bed_layout(
            bed_length_m=bed_length_m, bed_width_m=bed_width_m, plants=plants
        )

    # Open‑Meteo ERA5 archive (historical) tool.
    @mcp.tool()
    def tool_open_meteo_archive(
        location: str,
        start_date: str,
        end_date: str,
        daily_vars: list[str] | None = None,
    ) -> dict[str, Any]:
        """Historical daily data using Open‑Meteo ERA5 archive.

        Args:
            location: Location name to geocode.
            start_date: Inclusive start date (YYYY-MM-DD).
            end_date: Inclusive end date (YYYY-MM-DD).
            daily_vars: Optional list of daily variables; defaults include
                temperature and precipitation.
        """

        return get_weather_archive(
            location=location, start_date=start_date, end_date=end_date, daily_vars=daily_vars
        )

    # Meteostat station history tool.
    @mcp.tool()
    def tool_meteostat_history(
        location: str,
        start_date: str,
        end_date: str,
        fields: list[str] | None = None,
    ) -> dict[str, Any]:
        """Fetch daily station observations from Meteostat.

        Args:
            location: Location name to geocode.
            start_date: Inclusive start date (YYYY-MM-DD).
            end_date: Inclusive end date (YYYY-MM-DD).
            fields: Optional list of columns (e.g., tavg, tmin, tmax, prcp).
        """

        return meteostat_history(
            location=location, start_date=start_date, end_date=end_date, fields=fields
        )

    # Plant identification via Plant.id (top-N with details).
    @mcp.tool()
    def tool_identify_plant(
        image_url: str | None = None,
        image_base64: str | None = None,
        content_type: str | None = None,
        top_n: int = 3,
        plant_id_api_key: str | None = None,
    ) -> dict[str, Any]:
        """Identify the plant in an image and return top candidates.

        Provide exactly one of `image_url` or `image_base64`. If using base64,
        set `content_type` (e.g., "image/jpeg").
        """

        # BYOK policy: require caller key unless authenticated with required scope.
        try:
            from fastmcp.server.dependencies import get_access_token
        except Exception:  # pragma: no cover - safety
            def get_access_token():  # type: ignore
                return None

        token = get_access_token()
        caller_scopes = list(getattr(token, "scopes", []) or []) if token else None
        required_scope = os.getenv("GARDEN_INTERNAL_SCOPE", "internal")
        server_env_key = os.getenv("GARDEN_PLANT_ID_API_KEY")

        selected_key = choose_plant_id_key(
            plant_id_api_key, server_env_key, required_scope, caller_scopes
        )

        return identify_plant(
            image_url=image_url,
            image_base64=image_base64,
            content_type=content_type,
            top_n=top_n,
            plant_id_api_key=selected_key,
        )

    # Enrich plants with iNaturalist and Wikipedia summaries.
    @mcp.tool()
    def tool_enrich_plants(
        scientific_names: list[str], max_results: int = 3
    ) -> list[dict[str, Any]]:
        """Fetch enrichment data for plant scientific names."""

        return enrich_plants(scientific_names=scientific_names, max_results=max_results)

    # Fetch and extract readable text from a URL (for client-side RAG).
    @mcp.tool()
    def tool_fetch_url_text(
        url: str, max_chars: int = 20000, include_html: bool = False
    ) -> dict[str, Any]:
        """Fetch a URL and return extracted text and metadata (no LLM calls).

        Args:
            url: HTTP/HTTPS URL to fetch.
            max_chars: Trim extracted text to this many characters.
            include_html: Include raw HTML in output (debugging).

        Returns:
            Dict with url, title, description, language, text, and optionally html.
        """

        return fetch_url_text(url=url, max_chars=max_chars, include_html=include_html)

    # Batch version: fetch multiple URLs in one call.
    @mcp.tool()
    def tool_fetch_url_text_batch(
        urls: list[str], max_chars: int = 20000, include_html: bool = False
    ) -> list[dict[str, Any]]:
        """Fetch multiple URLs and return extracted text for each (no LLM).

        Args:
            urls: List of HTTP/HTTPS URLs to fetch.
            max_chars: Trim extracted text to this many characters per page.
            include_html: Include raw HTML for each page (debugging).

        Returns:
            List of per-URL dicts (url, title, description, language, text,
            optionally html). Errors appear per-item.
        """

        return fetch_url_text_batch(urls=urls, max_chars=max_chars, include_html=include_html)

    return mcp


def main() -> None:  # pragma: no cover - runtime entry
    """Run the MCP server over stdio."""
    # Load local environment (e.g., API keys) from .env if present.
    load_env()

    mcp = _build_server()
    # Blocks, serving MCP over stdio until terminated by the client/runtime.
    mcp.run()


if __name__ == "__main__":  # pragma: no cover
    main()
