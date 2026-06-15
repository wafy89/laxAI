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

# Pre-download the FastEmbed ONNX model (~17 MB) into the image so it
# doesn't consume memory / time downloading during Render startup.
RUN python -c "\
import os; \
os.environ['FASTEMBED_CACHE_DIR'] = '/app/.fastembed_cache'; \
from langchain_community.embeddings import FastEmbedEmbeddings; \
m = FastEmbedEmbeddings( \
    model_name='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', \
    cache_dir='/app/.fastembed_cache'); \
_ = m.embed_query('warm-up'); \
print('FastEmbed model cached successfully')"

# Copy frontend dist from builder
COPY --from=frontend-builder /app/frontend/dist frontend/dist

# Copy application code
COPY main.py .
COPY backend/ backend/
COPY ai_engine/ ai_engine/

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; import os; urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\", \"8000\")}/health')" || exit 1

CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
