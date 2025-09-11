# syntax=docker/dockerfile:1.7

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install curl for uv installer
RUN apt-get update -y && apt-get install -y --no-install-recommends curl ca-certificates \
  && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app

# Copy project files
COPY pyproject.toml README.md ./
COPY src ./src

# Install app with uv into the system environment (no dev deps)
RUN uv pip install --system .

# Expose default port (Cloud Run sets PORT dynamically)
EXPOSE 8080

# Defaults for HTTP runtime
ENV FASTMCP_HOST=0.0.0.0 \
    GARDEN_MCP_HTTP_TRANSPORT=streamable-http

# Start the HTTP transport server; FastMCP reads PORT from env
CMD ["uv", "run", "garden-mcp-server-http"]

