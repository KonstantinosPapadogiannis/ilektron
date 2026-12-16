# One image per Python service: build with --build-arg SERVICE=api|worker.
FROM python:3.12-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.13.16 /uv /usr/local/bin/uv

ARG SERVICE
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY services ./services
RUN uv sync --frozen --no-dev --package ilektron-${SERVICE}

RUN useradd --system --uid 10001 --no-create-home ilektron
USER ilektron
