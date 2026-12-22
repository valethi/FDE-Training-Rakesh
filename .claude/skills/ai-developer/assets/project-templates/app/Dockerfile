# syntax=docker/dockerfile:1.7
# Image for {{name}}. Build from the repository root:
#   docker build -f apps/{{name}}/Dockerfile -t {{name}}:dev .
# Runtime contract: monorepo-conventions.md §6 (port 8000, /health, UID 10001, read-only root FS).

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:{{uv_minor}} /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Workspace metadata first, so dependency layers are cached until the lock changes.
COPY pyproject.toml uv.lock ./
COPY libs/ libs/
COPY apps/{{name}}/ apps/{{name}}/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --package {{name}}

FROM python:3.12-slim AS runtime
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=build --chown=10001:10001 /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["uvicorn", "{{package}}.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "25"]
