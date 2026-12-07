FROM python:3.15.2-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
COPY .python-version pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.15.2-slim-bookworm
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" MCP_HOST=0.0.0.0 MCP_PORT=8083 PYTHONUNBUFFERED=1
USER 65532:65532
EXPOSE 8083
ENTRYPOINT ["sparkly-mcp"]
