from __future__ import annotations

import types
from typing import Any

import pytest


def _fake_ddgs_module(results: list[dict[str, Any]]):
    """Create a fake duckduckgo_search.DDGS class returning results."""

    class _FakeDDGS:
        def __enter__(self):  # pragma: no cover - trivial
            return self

        def __exit__(self, exc_type, exc, tb):  # pragma: no cover - trivial
            return False

        def text(self, query: str, max_results: int = 10, safesearch: str | None = None):
            assert query
            assert max_results > 0
            return results

    m = types.ModuleType("duckduckgo_search")
    m.DDGS = _FakeDDGS
    return m


@pytest.fixture(autouse=True)
def patch_duckduckgo_search(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake_ddgs_module(
        [
            {"title": "How to grow tomatoes", "href": "https://ex/tomato", "body": "Guide."},
            {"title": "Raised beds", "href": "https://ex/bed", "body": "Tips."},
        ]
    )
    # Ensure import within module sees our fake
    monkeypatch.setitem(__import__("sys").modules, "duckduckgo_search", fake)
    # If the module was imported previously, patch DDGS directly
    try:
        import garden_mcp_server.tools.search as search_mod  # type: ignore

        monkeypatch.setattr(search_mod, "DDGS", fake.DDGS, raising=False)
    except Exception:  # pragma: no cover - module may not be imported yet
        pass


def test_garden_search_returns_normalized_results() -> None:
    from garden_mcp_server.tools.search import garden_search

    out = garden_search("best soil for carrots", max_results=2)
    assert isinstance(out, list)
    assert out and set(out[0].keys()) == {"title", "url", "snippet"}


def test_garden_search_allowed_domains_and_dedupe(monkeypatch: pytest.MonkeyPatch) -> None:
    # Prepare fake results across same and different hosts
    data = [
        {"title": "A", "href": "https://a.example/1", "body": "A1"},
        {"title": "A2", "href": "https://a.example/2", "body": "A2"},  # same host
        {"title": "B", "href": "https://b.example/x", "body": "B"},
    ]
    fake = _fake_ddgs_module(data)
    monkeypatch.setitem(__import__("sys").modules, "duckduckgo_search", fake)
    import garden_mcp_server.tools.search as search_mod
    monkeypatch.setattr(search_mod, "DDGS", fake.DDGS, raising=False)

    from garden_mcp_server.tools.search import garden_search

    # unique_hosts=True should dedupe to A + B (2 results)
    out = garden_search("q", max_results=5, unique_hosts=True)
    assert len(out) == 2

    # allowed_domains filters to only b.example
    out2 = garden_search("q", max_results=5, allowed_domains=["b.example"])
    assert len(out2) == 1 and out2[0]["url"].startswith("https://b.example/")
