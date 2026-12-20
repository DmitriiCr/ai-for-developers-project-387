# Один образ: FastAPI отдаёт API и собранный фронтенд (docs/adr/0001-fastapi-serves-frontend.md).
# Контекст сборки — весь репозиторий: так собирает проверка Хекслета.
# Базовые образы закреплены по digest, digest обновляет Dependabot.

# node 26.14.0, как node = "26" в mise.toml.
FROM node:26-slim@sha256:0266f6c9d930c7e62881a56f737231ea23fc02b0e96703da0784a09032f71389 AS frontend
# Держать в согласии с pnpm в mise.toml.
ARG PNPM_VERSION=12.23.0
RUN npm install --global pnpm@${PNPM_VERSION}
WORKDIR /src
# Сначала только манифесты: слой с зависимостями переиспользуется, пока не меняется lock-файл.
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json frontend/
COPY spec/package.json spec/
RUN pnpm install --frozen-lockfile --filter @call-booking/frontend
COPY frontend/ frontend/
RUN pnpm --filter @call-booking/frontend run build

# uv 0.12.9, как в mise.toml.
FROM ghcr.io/astral-sh/uv:0.12.9@sha256:8b940d3a9d65bed080436972241af2e21c84b5e8c9193f7014ed71479ee795ff AS uv

# python 3.14.10.
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --locked --no-dev
COPY backend/app/ app/
COPY --from=frontend /src/frontend/dist/ static/
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER 10001
ENV PATH="/app/.venv/bin:${PATH}" \
    FRONTEND_DIST=/app/static
EXPOSE 8080
# exec: uvicorn становится главным процессом и сам получает SIGTERM.
# --workers 1 явно: данные в памяти одного процесса, а без флага uvicorn берёт число
# воркеров из WEB_CONCURRENCY, которую может выставить хостинг (ADR 0003).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
