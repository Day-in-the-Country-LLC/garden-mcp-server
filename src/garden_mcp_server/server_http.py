"""HTTP entrypoint for deploying the MCP server on Cloud Run.

This runs the FastMCP server using an HTTP transport (either SSE or
Streamable HTTP) listening on 0.0.0.0 and the port provided by the
`PORT` environment variable (as used by Cloud Run and similar platforms).

Environment variables:

- GARDEN_MCP_HTTP_TRANSPORT: one of `streamable-http` (default) or `sse`.
- PORT: port to bind (default: 8080 if not set by the platform).
- FASTMCP_*: optional fastMCP settings such as `FASTMCP_SSE_PATH`,
  `FASTMCP_MESSAGE_PATH`, `FASTMCP_STREAMABLE_HTTP_PATH`, etc.

Use `garden-mcp-server-http` to start the HTTP server.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

# Starlette request/response types for custom health endpoints
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response

from .env import load_env
from .server import _build_server
from .storage import generate_gcs_signed_upload_url

HttpTransport = Literal["streamable-http", "sse"]


@dataclass(frozen=True)
class HttpRuntimeConfig:
    host: str
    port: int
    transport: HttpTransport


def get_http_runtime_config() -> HttpRuntimeConfig:
    """Read HTTP runtime configuration from environment variables.

    Returns:
        HttpRuntimeConfig populated from env vars with safe defaults.
    """

    transport_env = os.getenv("GARDEN_MCP_HTTP_TRANSPORT", "streamable-http").lower()
    transport: HttpTransport = (
        "sse" if transport_env == "sse" else "streamable-http"
    )

    # Cloud Run sets PORT in the container. Default to 8080 for local runs.
    port_str = os.getenv("PORT", "8080")
    try:
        port = int(port_str)
    except ValueError:
        port = 8080

    # Bind on all interfaces in container environments.
    host = os.getenv("FASTMCP_HOST", "0.0.0.0")

    return HttpRuntimeConfig(host=host, port=port, transport=transport)


def main() -> None:  # pragma: no cover - runtime entry
    # Load local .env values, if present (no effect in Cloud Run by default).
    load_env()

    cfg = get_http_runtime_config()
    server = _build_server()

    # Register lightweight health and readiness endpoints.
    register_http_util_routes(server)

    # Run FastMCP using HTTP/SSE transport. Paths can be tuned with FASTMCP_* envs.
    server.run(transport=cfg.transport, host=cfg.host, port=cfg.port)


if __name__ == "__main__":  # pragma: no cover
    main()


def register_http_util_routes(server) -> None:
    """Attach simple health and readiness routes to the FastMCP server.

    - GET /healthz -> JSON {"status":"ok"}
    - GET /readyz -> plain text "ok"
    """

    @server.custom_route("/healthz", methods=["GET"], name="healthz")
    async def _health(_: Request) -> Response:  # pragma: no cover - trivial
        return JSONResponse({"status": "ok"})

    @server.custom_route("/readyz", methods=["GET"], name="readyz")
    async def _ready(_: Request) -> Response:  # pragma: no cover - trivial
        return PlainTextResponse("ok")

    @server.custom_route("/upload-url", methods=["POST"], name="upload_url")
    async def _upload_url(request: Request) -> Response:
        """Create a signed GCS upload (PUT) URL and a paired signed GET URL.

        Request JSON:
            {
              "file_name": "uploads/uuid.jpg",
              "content_type": "image/jpeg",
              "expires_seconds": 900,           # optional
              "bucket": "my-bucket"             # optional (else env)
            }

        Response JSON:
            {
              "bucket": "...",
              "object_name": "uploads/uuid.jpg",
              "upload_url": "...",
              "get_url": "...",
              "method": "PUT",
              "headers": {"Content-Type": "image/jpeg"},
              "expires_seconds": 900
            }
        """

        # Enforce policy: disabled | internal | public
        policy = os.getenv("GARDEN_UPLOAD_URL_POLICY", "internal").lower()
        if policy not in {"disabled", "internal", "public"}:
            policy = "internal"

        if policy == "disabled":  # pragma: no cover - policy branch
            return JSONResponse({"error": "upload-url disabled"}, status_code=404)

        if policy == "internal":
            try:  # pragma: no cover - depends on auth configuration
                from fastmcp.server.dependencies import get_access_token as _get_token
            except Exception:  # pragma: no cover - safety
                def _get_token():  # type: ignore
                    return None

            token = _get_token()
            required_scope = os.getenv("GARDEN_INTERNAL_SCOPE", "internal")
            scopes = list(getattr(token, "scopes", []) or []) if token else []
            if required_scope not in scopes:
                return JSONResponse({"error": "forbidden"}, status_code=403)

        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON"}, status_code=400)

        file_name = str(data.get("file_name") or "").strip()
        content_type = str(data.get("content_type") or "").strip()
        expires_seconds = int(data.get("expires_seconds") or 900)
        bucket = (str(data.get("bucket")).strip() or None) if data.get("bucket") else None

        if not file_name or "/.." in file_name or file_name.startswith(".."):
            return JSONResponse({"error": "Invalid file_name"}, status_code=400)
        if not content_type or not content_type.startswith("image/"):
            return JSONResponse({"error": "content_type must be an image/*"}, status_code=400)

        try:
            pair = generate_gcs_signed_upload_url(
                file_name=file_name,
                content_type=content_type,
                expires_seconds=expires_seconds,
                bucket=bucket,
            )
        except Exception as exc:  # pragma: no cover
            return JSONResponse({"error": str(exc)}, status_code=500)

        return JSONResponse(
            {
                "bucket": pair.bucket,
                "object_name": pair.object_name,
                "upload_url": pair.upload_url,
                "get_url": pair.get_url,
                "method": "PUT",
                "headers": {"Content-Type": pair.content_type},
                "expires_seconds": pair.expires_seconds,
            }
        )
