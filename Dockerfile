# Multi-stage: dependencias compiladas num estagio e copiadas para uma imagem slim sem pip/cache.
FROM python:3.11-slim AS deps
WORKDIR /app
COPY requirements-app.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-app.txt

FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall -y setuptools wheel pip \
    && useradd --create-home --shell /bin/bash appuser
COPY --from=deps /install /usr/local
COPY src ./src
USER appuser
ENV APP_PORT=8003 PYTHONUNBUFFERED=1
EXPOSE 8003
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8003/health')"
CMD ["sh", "-c", "uvicorn src.api.main:app --host 0.0.0.0 --port ${APP_PORT}"]
