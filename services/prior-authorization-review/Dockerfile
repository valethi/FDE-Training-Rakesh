# PA Review Service - local container (synthetic data only; real PHI needs a BAA and compliance review)
FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PA_PROMPTS_DIR=/app/prompts PA_DB_PATH=/data/pa.db PA_API_KEYS_FILE=/app/config/api-keys.json
RUN useradd --create-home --uid 10001 app && mkdir -p /data /app/config && chown -R app:app /data
COPY --from=build /install /usr/local
COPY config/api-keys.dev.json /app/config/api-keys.json
COPY prompts /app/prompts
USER app
WORKDIR /app
EXPOSE 8090
VOLUME ["/data"]
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8090/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "pa_review.api:app_from_env", "--factory", "--host", "0.0.0.0", "--port", "8090", "--no-server-header"]
