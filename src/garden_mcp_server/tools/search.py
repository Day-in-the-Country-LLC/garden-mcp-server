"""Garden web search tool using DuckDuckGo.

This module provides a small wrapper over `duckduckgo-search` to fetch
text-based search results suitable for answering gardening questions.
"""

from __future__ import annotations

from urllib.parse import urlparse

try:
    from duckduckgo_search import DDGS
except Exception as exc:  # pragma: no cover - handled at runtime if missing
    raise SystemExit(
        "duckduckgo-search is required. Install with: pip install duckduckgo-search"
    ) from exc


def garden_search(
    query: str,
    max_results: int = 5,
    *,
    allowed_domains: list[str] | None = None,
    unique_hosts: bool = False,
) -> list[dict[str, str]]:
    """Search the web for gardening-related information.

    Args:
        query: Search query, ideally phrased as a garden-specific question.
        max_results: Maximum number of results to include.

    Returns:
        A list of result dicts with `title`, `url`, and `snippet`.
    """

    max_results = max(1, min(int(max_results), 25))

    # Use safe search to avoid noisy results.
    with DDGS() as ddgs:
        results = ddgs.text(query, max_results=max_results, safesearch="moderate") or []

    # Normalize field names and optionally filter/dedupe.
    out: list[dict[str, str]] = []
    seen_hosts: set[str] = set()
    allowed = {(d or "").lower() for d in (allowed_domains or [])}

    for item in results:
        title = str(item.get("title") or "")
        url = str(item.get("href") or "")
        snippet = str(item.get("body") or "")

        host = (urlparse(url).hostname or "").lower()
        if allowed and host not in allowed:
            continue
        if unique_hosts:
            if host in seen_hosts:
                continue
            seen_hosts.add(host)

        out.append({"title": title, "url": url, "snippet": snippet})

    return out
