# ============================================================
# Stage 1 — builder: install all Python dependencies
# ============================================================
FROM python:3.12-slim AS builder
WORKDIR /build

# Install deps into /root/.local so we can copy them cleanly
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ============================================================
# Stage 2 — runtime: lean image with only what the app needs
# ============================================================
FROM python:3.12-slim AS runtime
WORKDIR /app

# Copy installed packages from the builder stage
COPY --from=builder /root/.local/lib /root/.local/lib
COPY --from=builder /root/.local/bin /root/.local/bin

# Make user-installed binaries and packages visible
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Copy the application source and project metadata
COPY pyproject.toml .
COPY src/ ./src/
# hatchling requires the readme file declared in pyproject.toml to exist
COPY README.md .

# Install the ea_agent package itself (deps already copied above)
RUN pip install --no-cache-dir --no-deps --user .

# SQLite databases and APScheduler job store live here
RUN mkdir -p /app/data

EXPOSE 8080

# Lightweight healthcheck using the stdlib — no curl needed in the image
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

CMD ["uvicorn", "ea_agent.app.main:app", "--host", "0.0.0.0", "--port", "8080"]
