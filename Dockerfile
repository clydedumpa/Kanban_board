FROM node:22-alpine AS frontend-build

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci

COPY frontend ./

RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.8.22 /uv /uvx /bin/
COPY --from=frontend-build /app/frontend/out ./frontend/out

COPY backend/pyproject.toml ./backend/pyproject.toml

RUN uv sync --project backend --no-dev

COPY backend ./backend

EXPOSE 8000

CMD ["sh", "-c", "uv run --project backend --no-sync uvicorn --app-dir /app/backend app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
