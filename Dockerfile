FROM ghcr.io/astral-sh/uv:0.13.15-python3.14-trixie-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first, so a code change does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# The build backend needs README.md and LICENSE for the package metadata.
COPY README.md LICENSE ./
COPY kgi_mcp ./kgi_mcp
RUN uv sync --frozen --no-dev --no-editable

RUN groupadd --system --gid 10001 kgi \
    && useradd --system --uid 10001 --gid kgi --no-create-home kgi

ENV PATH="/app/.venv/bin:$PATH" \
    KGI_MCP_TOKENS_FILE=/config/tokens.toml

# The server reads config.toml from its working directory, so a mounted
# /config/config.toml is used without extra arguments.
WORKDIR /config
USER kgi
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["kgi-mcp", "serve", "--transport", "http", "--host", "0.0.0.0", "--port", "8000"]
