# Node is used only to produce static assets.
FROM node:22.21.1-alpine3.22@sha256:b2358485e3e33bc3a33114d2b1bdb18cdbe4df01bd2b257198eb51beb1f026c5 AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12.15-slim-bookworm@sha256:34386ef0cb081344d7ec1c103ba398e6e9f64e9ab3a1509accc92a4e24a07258 AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.8.22@sha256:9874eb7afe5ca16c363fe80b294fe700e460df29a55532bbfea234a0f12eddb1 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
# Import from src; do not resolve unlocked build-system packages.
RUN uv sync --frozen --no-dev --no-install-project --no-cache

FROM python:3.12.15-slim-bookworm@sha256:34386ef0cb081344d7ec1c103ba398e6e9f64e9ab3a1509accc92a4e24a07258 AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHON_DOTENV_DISABLED=1 \
    PYTHONPATH=/app/src \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/cache \
    PATH=/app/.venv/bin:$PATH \
    DATABASE_URL=sqlite:////data/mapscout.db \
    PORT=8000

WORKDIR /app

RUN groupadd --gid 10001 mapscout \
    && useradd --uid 10001 --gid 10001 --no-create-home mapscout \
    && mkdir -p /data /backups \
    && chown 10001:10001 /data /backups \
    && chmod 700 /data /backups
COPY --from=dependencies /app/.venv /app/.venv
COPY src/ /app/src/
COPY scripts/sqlite_backup.py /app/scripts/sqlite_backup.py
COPY scripts/start_render_artificial.py /app/scripts/start_render_artificial.py
COPY scripts/seed_deployment_validation.py /app/scripts/seed_deployment_validation.py
COPY --from=frontend-builder /frontend/dist /app/frontend/dist

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
# Provision SQLite explicitly with python -m mapscout.cli preparar-banco first.
# No schema preparation belongs in this CMD; see deploy/PREPARACAO_SQLITE.md.
CMD ["sh", "-c", "exec python -m uvicorn mapscout.web.app:app --host 0.0.0.0 --port \"${PORT:-8000}\" --workers 1 --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-127.0.0.1}\""]
