FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH" RESEARCH_AGENTS_DIR=/app/agents
COPY service/pyproject.toml service/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY service/src ./src
COPY service/agents ./agents
RUN uv sync --frozen --no-dev
ENTRYPOINT ["python", "-m", "solidus.app"]
CMD ["api"]
