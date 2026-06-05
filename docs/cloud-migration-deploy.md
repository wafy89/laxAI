# Cloud Migration — Summary & Deployment Guide

## What Changed

The project moved from a local-development setup (SQLite + FAISS + filesystem uploads) to cloud-native services suitable for Oracle Cloud free-tier deployment.

| Before | After | Why |
|--------|-------|-----|
| SQLite (`api.db` + `ai.db`) | PostgreSQL on Neon | Concurrency, persistence |
| FAISS index (`faiss_index/`) | PGVector on Neon | Auto-persistent, no manual save |
| Local `/uploads/` | Cloudflare R2 (S3-compatible) | Persistent file storage |
| Langfuse tracing | Removed (optional) | Free tier doesn't need it |
| In-memory `_session_files` dict | Chat history scan | Survives restarts, scales to workers |
| `@retry_on_lock` decorator | Removed | PostgreSQL handles concurrency natively |
| `allow_origins=["*"]` | Reads `CORS_ORIGIN` env var | Security hardening |

## Migration Commits (in order)

```
72f9314  deps — add langchain-postgres, psycopg2-binary, boto3; remove faiss-cpu, langfuse
5139ab0  db — create shared PostgreSQL engine, remove SQLite, update all 17 imports
a6bf283  vector — replace FAISS with PGVectorStore, update embedding service + admin endpoint
09b48c8  storage — add R2 file storage with local fallback, update admin/file routes
e1f0700  serve — mount frontend/dist/ via StaticFiles, add SPA catch-all
a6f05e5  rate-limit — add in-memory sliding window limiter + wire into chat POST
a2daf9d  fix — remove _session_files in-memory dict, scan chat history instead
b3c1bf1  fix — remove @retry_on_lock decorator (PostgreSQL handles concurrency)
bc6e66b  main — tighten CORS to CORS_ORIGIN env var, clean up imports
03fd2f6  fix — upload shadowing, vector-store no-op for SQLite, handle PGEngine async import
77ac3aa  fix — vector-store-info shows file chunks from UploadedFileModel in SQLite mode
```

## Deployment Flow

```mermaid
flowchart TD
    A[Provision Oracle Cloud VM] --> B[Install Docker + Python 3.12+]
    B --> C[Clone repo on branch cloud-migration]
    C --> D[Set up .env with cloud service credentials]

    D --> E[Create Neon PostgreSQL DB]
    D --> F[Create Cloudflare R2 bucket]
    D --> G[Set GROQ_API_KEY]

    E --> H[Run: pip install -r requirements.txt]
    F --> H
    G --> H

    H --> I[uvicorn main:app --host 0.0.0.0 --port 8000]
    I --> J[Health check: /health]
    J --> K{Nginx/apache reverse proxy + SSL?}
    K -->|Yes| L[Configure nginx with Let's Encrypt]
    K -->|No| M[Direct HTTP — OK for internal/ test]

    L --> N[Frontend serves from FastAPI / → dist/]
    M --> N

    N --> O[Done]
```

## Required Environment Variables

| Variable | Value | Source |
|----------|-------|--------|
| `NEON_DATABASE_URL` | `postgresql://user:pass@ep-xxx.us-east-2.aws.neon.tech/neondb?sslmode=require` | Neon dashboard |
| `GROQ_API_KEY` | `gsk_xxx` | Groq console |
| `SECRET_KEY` | Random 32+ char string | Generate yourself |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | VM (keep local) |
| `R2_ACCOUNT_ID` | UUID from R2 dashboard | Cloudflare R2 |
| `R2_ACCESS_KEY_ID` | `xxx` | R2 API tokens |
| `R2_SECRET_ACCESS_KEY` | `xxx` | R2 API tokens |
| `R2_BUCKET_NAME` | `my-app-uploads` | Your bucket name |
| `CORS_ORIGIN` | `https://your-domain.com` | Your domain |

>`CORS_ORIGIN` defaults to `*` when unset — change to your domain in production.

## First-Run Steps on VM

```bash
# 1. Create venv + install deps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Start Ollama (bge-m3 for embeddings)
ollama pull bge-m3
ollama serve &
sleep 3

# 3. Run the app — tables auto-create on first import
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2
```

## Key Files to Verify

| File | Purpose |
|------|---------|
| `backend/db/engine.py` | Single PostgreSQL engine (replaces both old sqlites) |
| `backend/services/file_storage.py` | R2 upload/download with local fallback |
| `backend/services/rate_limiter.py` | User (20/hr) + global (50/5min) limits |
| `backend/core/deps.py` | FastAPI dependency that wires rate limiter |
| `ai_engine/db/vector_store.py` | PGVectorStore (replaces FAISS) |
| `ai_engine/agent/tools/file_tools.py` | Request-scoped flags (no more in-memory dict) |

## Rollback

To revert to local dev, checkout `main` and re-run `pip install -r requirements.txt` from `main` — the old deps (`faiss-cpu`) are still in `main`'s `requirements.txt`.
