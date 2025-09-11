from __future__ import annotations

import pytest


def test_server_builds_with_fastmcp() -> None:
    fastmcp = pytest.importorskip("fastmcp")

    from garden_mcp_server.server import _build_server

    server = _build_server()
    assert isinstance(server, fastmcp.FastMCP)

