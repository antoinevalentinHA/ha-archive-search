FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HA_SEARCH_VERSIONS_ROOT=/versions
ENV HA_SEARCH_CLI=/usr/local/bin/ha-archive-search
ENV HA_SEARCH_TIMEOUT=15
ENV HA_SEARCH_MAX_QUERY_LEN=200

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ripgrep \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md LICENSE /app/
COPY src /app/src

RUN pip install --no-cache-dir .

RUN adduser --disabled-password --gecos "" appuser \
    && chown -R appuser:appuser /app \
    && chmod -R u+rX /app

USER appuser

EXPOSE 8099

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8099/health', timeout=3).read()" || exit 1

CMD ["python3", "-m", "ha_archive_search.webapp"]
