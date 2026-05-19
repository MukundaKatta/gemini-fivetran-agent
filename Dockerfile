# Cloud Run image: Python + uv (so `uvx fivetran-mcp` works).
FROM python:3.12-slim

# Install uv — needed to spawn the Fivetran MCP server via `uvx`.
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -LsSf https://astral.sh/uv/install.sh | sh \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/root/.local/bin:${PATH}"

# Pre-resolve the MCP server so we don't pay uvx-fetch latency on first request.
RUN uvx --from git+https://github.com/fivetran/fivetran-mcp fivetran-mcp --help >/dev/null 2>&1 || true

WORKDIR /app
COPY pyproject.toml ./
COPY agent ./agent
RUN pip install --no-cache-dir .

ENV PORT=8080
EXPOSE 8080

CMD ["adk", "web", "--host=0.0.0.0", "--port=8080", "."]
