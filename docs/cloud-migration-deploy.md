# Cloud Migration — Summary & Deployment Guide

## What Changed

The project moved from a local-development setup (SQLite + FAISS + filesystem uploads) to cloud-native services deployed on **Render.com** via Docker.

> **Note:** Oracle Cloud free-tier was the original plan, but the project now deploys on Render.
> The embedding model switched from Ollama bge-m3 (requires external server) to **FastEmbed** (runs in-process, no separate service needed).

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
    A[Push to GitHub main branch] --> B[Render auto-detects render.yaml]
    B --> C[Render builds Docker image]
    C --> D[Set env vars in Render dashboard]
    D --> E[Render starts container]
    E --> F[Health check: /health]
    F --> G[Done - https://lexai.onrender.com]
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

## First-Run Steps on Render

1. Push `main` to GitHub
2. In Render dashboard → New Web Service → connect your GitHub repo
3. Render auto-detects `render.yaml` — select it
4. Set the following **Environment Variables** (secret, not in repo):
   - `GROQ_API_KEY`
   - `SECRET_KEY`
   - `NEON_DATABASE_URL`
   - `CORS_ORIGIN` → `https://lexai.onrender.com`
5. Deploy — Render builds the Docker image and starts the service
6. Visit `https://lexai.onrender.com`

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
