FROM python:3.12-slim@sha256:0d2e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e AS builder

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.4.28 /uv /usr/local/bin/uv

# Create app directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies in frozen mode, no dev, no editable
RUN uv sync --frozen --no-dev --no-editable

# Copy application code
COPY banglatau/ /app/banglatau/
COPY sql/ /app/sql/
COPY scripts/ /app/scripts/

# Runtime stage
FROM python:3.12-slim@sha256:0d2e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e8c7e

# Create non-root user
RUN groupadd -g 10001 banglatau && useradd -u 10001 -g banglatau -m banglatau

# Copy .venv from builder
COPY --from=builder /app/.venv /app/.venv

# Set environment
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp

# Create workspace dir for results
RUN mkdir -p /workspace/results && chown 10001:10001 /workspace/results

# Work as non-root user
USER 10001:10001

# Default command
ENTRYPOINT ["banglatau"]

CMD ["run", "oracle", "--all"]
