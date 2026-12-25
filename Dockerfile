FROM node:26-slim AS frontend
WORKDIR /app
COPY web ./web
RUN npm install --global "$(node -p "require('./web/package.json').packageManager")"
RUN pnpm --dir web install --frozen-lockfile && pnpm --dir web build

FROM python:3.12-slim
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 PATH="/app/.venv/bin:$PATH" RESEARCH_AGENTS_DIR=/app/agents RESEARCH_FRONTEND_DIR=/app/web-dist
COPY service/pyproject.toml service/uv.lock ./
RUN --mount=from=ghcr.io/astral-sh/uv:latest,source=/uv,target=/bin/uv uv sync --frozen --no-dev --no-install-project
COPY service/src ./src
COPY service/agents ./agents
RUN --mount=from=ghcr.io/astral-sh/uv:latest,source=/uv,target=/bin/uv uv sync --frozen --no-dev
COPY --from=frontend /app/web/dist ./web-dist
ENTRYPOINT ["python", "-m", "solidus.app"]
CMD ["api"]
