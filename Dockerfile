# Workflow Orchestration Queue - Python Application
# Multi-stage build for optimized production image

# ============================================================================
# Stage 1: Builder
# ============================================================================
FROM python:3.12-slim AS builder

# Install uv - Rust-based Python package manager
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Set environment variables
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Copy dependency definitions first for better caching
COPY pyproject.toml ./

# Install dependencies (no source needed yet)
RUN uv pip install --system --no-cache -e .

# ============================================================================
# Stage 2: Production
# ============================================================================
FROM python:3.12-slim AS production

# Install uv for runtime
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Create non-root user for security
RUN groupadd --gid 1000 appgroup && \
    useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home appuser

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    # Application settings (override with environment variables)
    LOG_LEVEL=INFO

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# IMPORTANT: Copy source code BEFORE editable install
# This is required for uv pip install -e . to work correctly
COPY pyproject.toml ./
COPY src/ ./src/

# Install the package in editable mode
RUN uv pip install --system --no-cache -e .

# Copy scripts and configuration
COPY scripts/ ./scripts/

# Set ownership to non-root user
RUN chown -R appuser:appgroup /app

# Switch to non-root user
USER appuser

# Expose the application port
EXPOSE 8000

# Health check using Python stdlib (no curl dependency)
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# Default command: run the notifier service
CMD ["python", "-m", "src.notifier_service"]
