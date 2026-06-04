# Cloud Migration — Step-by-Step Execution Plan

**Branch:** `cloud-migration` (no push, no merge until all steps verified)

---

## Step 1: Update Dependencies
- `requirements.txt`: add `langchain-postgres`, `psycopg2-binary`, `boto3`; remove `faiss-cpu`
- `.env.example`: add `NEON_DATABASE_URL`, `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `CORS_ORIGIN`; remove `LANGFUSE_*`, `API_DATABASE_URL`, `AI_DATABASE_URL`

## Step 2: Create Shared PostgreSQL Engine
- Create `backend/db/engine.py` — single PostgreSQL engine (reads `NEON_DATABASE_URL`)
- Keep `get_db()` from `backend/db/api/sqlite.py` (move it to new engine)
- Keep `retry_on_lock` decorator from `ai_engine/db/sqlite.py` (will remove in Step 7)
- Update all imports across the project to use `backend.db.engine`
- Remove old `backend/db/api/sqlite.py` and `ai_engine/db/sqlite.py`

## Step 3: Replace FAISS → PGVectorStore
- Rewrite `ai_engine/db/vector_store.py`:
  - Keep `get_embeddings_model()` (Ollama bge-m3 — unchanged)
  - Replace FAISS functions with PGVectorStore + PGEngine from `langchain_postgres`
  - `PGVectorStore.create(embeddings=..., table_name="document_embeddings", vector_size=1024)`
- Rewrite `backend/services/embedding_service.py`:
  - `delete_vector_embeddings(file_id)` → `DELETE FROM document_embeddings WHERE file_id = ?`
- Update `ai_engine/services/rag_service.py`:
  - Use new `get_documents_store()` / `add_documents()` from new vector_store
  - Remove `save_documents_store()` calls (pgvector persists automatically)

## Step 4: Create R2 File Storage
- Create `backend/services/file_storage.py`:
  - `upload_file(file_id, file_path)`, `download_file(file_id)`, `delete_file(file_id)`
  - S3-compatible API via boto3
  - Falls back to local filesystem when R2 not configured (for dev)
- Update `backend/api/v1/routes_admin.py`:
  - Upload to R2 instead of `/uploads/`
  - Download from R2 for embedding
- Update `backend/api/v1/routes_files.py`:
  - Stream file from R2 instead of local filesystem

## Step 5: Serve Frontend from FastAPI
- Update `main.py`:
  - Mount `StaticFiles` at `/` serving `frontend/dist/`
  - Add catch-all SPA route for client-side routing

## Step 6: Rate Limiter
- Create `backend/services/rate_limiter.py`:
  - In-memory sliding window per user (20 req/hr)
  - Global limit (50 req/5min)
- Create `backend/core/deps.py` with `rate_limit` dependency
- Wire into `POST /api/v1/chat/` and `POST /api/v1/chat/agentic`

## Step 7: Fix In-Memory State + Cleanup
- Update `ai_engine/agent/tools/file_tools.py`:
  - `_session_files` dict is lost on restart — read file content from chat history instead
- Remove `@retry_on_lock` decorator from `ai_engine/db/sqlite.py`
  - PostgreSQL handles concurrency natively — `@retry_on_lock` catches wrong error

## Step 8: Final main.py Cleanup
- Single engine init (no ALTER TABLE migrations — PostgreSQL has proper schemas)
- Tighten CORS: `allow_origins=[os.getenv("CORS_ORIGIN", "*")]`
- Remove `LANGFUSE_*` references (optional tracing removed from .env.example)
- Remove stale `_periodic_private_cleanup` (postgres handles sessions natively — keep for now, adapt later)

---

## Per-Step Commit Strategy

Each step is one commit. Commits are tagged `[cloud-migration]` for easy tracking.
No push until all steps are verified with a build test.
