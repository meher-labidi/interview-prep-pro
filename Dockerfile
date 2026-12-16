# Single-container build for Render: React is built, then served by Django (WhiteNoise).
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 FRONTEND_DIST=/app/frontend_dist
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/ .
COPY --from=web /web/dist ./frontend_dist
RUN sed -i 's/\r$//' entrypoint.sh && useradd --create-home --uid 1000 app && chown -R app:app /app
USER app
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
# One worker keeps memory under the free plan's 512 MB.
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 8 --timeout 180 --access-logfile -"]
