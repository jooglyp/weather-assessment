FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app

ARG UV_EXTRAS=""

RUN apt-get update \
  && apt-get install -y --no-install-recommends bash ca-certificates \
  && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir uv

# Install dependencies first (better layer caching)
COPY pyproject.toml uv.lock ./
RUN if [ -n "$UV_EXTRAS" ]; then \
      uv sync --frozen --no-dev --no-install-project --extra "$UV_EXTRAS"; \
    else \
      uv sync --frozen --no-dev --no-install-project; \
    fi

# Copy source and install the project
COPY LICENSE ./LICENSE
COPY README.md ./README.md
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini
COPY src ./src
COPY scripts ./scripts
RUN if [ -n "$UV_EXTRAS" ]; then \
      uv sync --frozen --no-dev --extra "$UV_EXTRAS"; \
    else \
      uv sync --frozen --no-dev; \
    fi

EXPOSE 8000

CMD ["uv", "run", "wx", "api", "--host", "0.0.0.0", "--port", "8000"]
