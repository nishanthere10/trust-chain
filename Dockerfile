FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_INTERACTION=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

WORKDIR /app
COPY docket/server/pyproject.toml docket/server/uv.lock /app/docket/server/
RUN cd /app/docket/server && uv sync --no-dev --frozen --no-install-project

COPY . /app

WORKDIR /app/docket/server
RUN uv sync --no-dev --frozen \
    && mkdir -p /app/docket/server/data /app/docket/server/.cache \
    && TRUSTCHAIN_DB_PATH=/app/docket/server/data/trustchain.db uv run --no-sync python scripts/seed.py \
    && uv run --no-sync python -c "from app.ai.rag import RetrievalIndex; idx = RetrievalIndex(); idx.build(); idx.close()"

ENV PORT=8000 \
    TRUSTCHAIN_DB_PATH=/app/docket/server/data/trustchain.db \
    DOCKET_SITE_ONLY=1

EXPOSE 8000

CMD ["sh", "-c", "uv run --no-sync trustchain serve --host 0.0.0.0 --port ${PORT:-8000}"]
