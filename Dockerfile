# syntax=docker/dockerfile:1
# One image for a local run (docker compose up) and for any container host (Render, Cloud Run).
# The Groq key is never baked in: the host or docker compose passes it in at run time.

FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

# EMBEDDING_THREADS=1: on a free host's 0.1 CPU, one ONNX thread cut startup from 143 s to
# 45 s and a query embedding from about 10 s to 0.02 s (measured with docker --cpus 0.1).
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    GROUNDED_AGENT_DATA_DIR=/app/data \
    FASTEMBED_CACHE_PATH=/app/.fastembed_cache \
    EMBEDDING_THREADS=1

WORKDIR /app
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/.fastembed_cache && chown app /app/.fastembed_cache

# Dependencies first, so a code change doesn't reinstall them.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN uv sync --locked --no-dev

# Bake the embedding model into the image, so a cold start never downloads it.
USER app
RUN python -c "from grounded_agent.retrieval.dense import FastEmbedEmbedder; \
FastEmbedEmbedder().embed_query('warm up')"

COPY --chown=app data ./data
COPY --chown=app api ./api
COPY --chown=app web ./web

EXPOSE 8000
# Hosts set PORT (Render uses 10000); locally it defaults to 8000. Proxy headers let the
# per-client rate limit see the caller's address behind the host's load balancer.
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
