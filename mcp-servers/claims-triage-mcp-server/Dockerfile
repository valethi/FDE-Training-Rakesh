# Claims Triage MCP Server – local container (Streamable HTTP on port 8000)
FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CLAIMS_MCP_TRANSPORT=http \
    CLAIMS_MCP_HOST=0.0.0.0 \
    CLAIMS_MCP_PORT=8000 \
    CLAIMS_MCP_DATA_DIR=/data \
    CLAIMS_MCP_API_KEYS_FILE=/app/config/api-keys.json
RUN useradd --create-home --uid 10001 mcp && mkdir -p /data /app/config && chown mcp:mcp /data
COPY --from=build /install /usr/local
COPY config/api-keys.dev.json /app/config/api-keys.json
USER mcp
WORKDIR /app
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
ENTRYPOINT ["claims-triage-mcp"]
CMD ["serve"]
