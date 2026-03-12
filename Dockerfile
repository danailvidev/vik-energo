FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy manifests first for layer caching
COPY pyproject.toml uv.lock* README.md ./
# src must exist so hatchling can resolve the package during install
COPY src/ ./src/

# Install the project and all dependencies into the system Python
RUN uv pip install --system --no-cache .

# Create data directory for SQLite
RUN mkdir -p /app/data

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

CMD ["python", "-m", "vik_energo.main"]
