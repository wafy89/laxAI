# ---- Stage 1: Frontend build ----
FROM node:22-alpine AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# ---- Stage 2: Python runtime ----
FROM python:3.12-slim

WORKDIR /app

# System deps: psycopg2 needs libpq, boto3 needs SSL/ca-certificates
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy frontend dist from builder
COPY --from=frontend-builder /app/frontend/dist frontend/dist

# Copy application code
COPY main.py .
COPY backend/ backend/
COPY ai_engine/ ai_engine/

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; import os; urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\", \"8000\")}/health')" || exit 1

CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 2
