from __future__ import annotations

from garden_mcp_server.server_http import HttpRuntimeConfig, get_http_runtime_config


def test_http_runtime_config_defaults(monkeypatch) -> None:
    monkeypatch.delenv("GARDEN_MCP_HTTP_TRANSPORT", raising=False)
    monkeypatch.delenv("PORT", raising=False)
    monkeypatch.delenv("FASTMCP_HOST", raising=False)

    cfg = get_http_runtime_config()
    assert isinstance(cfg, HttpRuntimeConfig)
    assert cfg.transport == "streamable-http"
    assert cfg.port == 8080
    assert cfg.host == "0.0.0.0"


def test_http_runtime_config_env_overrides(monkeypatch) -> None:
    monkeypatch.setenv("GARDEN_MCP_HTTP_TRANSPORT", "sse")
    monkeypatch.setenv("PORT", "9090")
    monkeypatch.setenv("FASTMCP_HOST", "127.0.0.1")

    cfg = get_http_runtime_config()
    assert cfg.transport == "sse"
    assert cfg.port == 9090
    assert cfg.host == "127.0.0.1"
