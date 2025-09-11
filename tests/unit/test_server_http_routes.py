from __future__ import annotations

from garden_mcp_server.server import _build_server
from garden_mcp_server.server_http import register_http_util_routes


def test_register_http_util_routes_adds_health_endpoints() -> None:
    server = _build_server()
    register_http_util_routes(server)
    routes = server._get_additional_http_routes()
    paths = [getattr(r, "path", None) for r in routes]
    assert "/healthz" in paths
    assert "/readyz" in paths
    assert "/upload-url" in paths
