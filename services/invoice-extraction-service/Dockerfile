# Invoice Extraction Service – HTTP API container (FR-030, local hosting)
FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install ".[api]"

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    INVOICE_PRICES_FILE=/app/config/prices.json \
    INVOICE_OUTPUT_DIR=/data/out
RUN useradd --create-home --uid 10001 app && mkdir -p /data/out /app/config && chown -R app:app /data
COPY --from=build /install /usr/local
COPY config/prices.json /app/config/prices.json
USER app
WORKDIR /app
EXPOSE 8080
VOLUME ["/data"]
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "invoice_extractor.api:app_from_env", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-server-header"]
