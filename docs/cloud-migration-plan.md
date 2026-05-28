# Cloud Migration Plan: Free & Deployable AI Stack

## Do I still need a vector DB when using cloud embeddings?

**Yes.** Cloud embedding APIs (Cohere, OpenAI, etc.) only convert text → vector. You still need:

1. **Storage** — to persist the document chunks alongside their vectors
2. **Indexing** — to build a searchable index (ANN/HNSW/IVFFlat) for fast retrieval
3. **Similarity search** — to find relevant documents at query time

All three are what a vector database does. The good news: with **pgvector** (a PostgreSQL extension), your SQL database and vector database can be the **same** instance — no extra service, API, or cost.

---

## Target Architecture (all free, all cloud, no credit card)

| Component | Before (local) | After (cloud) | Free Tier |
|-----------|----------------|---------------|-----------|
| **LLM** | OpenAI GPT-4o-mini (key expires) | **Groq** — Llama 3.3 70B | 30 RPM, 1,000 RPD, no CC |
| **Embeddings** | Ollama bge-m3 (local setup) | **Cohere** — embed-multilingual-v3.0 | 2,000 inputs/min, no CC |
| **SQL DB** | SQLite (two files: api.db, ai.db) | **Neon** PostgreSQL (single instance) | 0.5 GB, 100 CU-hr/mo, no CC |
| **Vector DB** | FAISS (local filesystem) | **Neon pgvector** (same DB as SQL) | Included in free plan |
| **File Storage** | Local `/uploads/` dir | **Cloudflare R2** | 10 GB, no CC |
| **Frontend** | Vite dev server | **FastAPI serves `frontend/dist/`** | Same service as backend |
| **Hosting** | Local machine | **Render** / **Fly.io** | Free tier available |

**Zero credit cards required.** Groq and Cohere need no payment info to sign up. Neon's free plan has no CC requirement.

---

## Frequently Asked Questions

### Will the frontend be hosted alongside the backend?

**Either way works.** There are two approaches:

**Option A (recommended): FastAPI serves the frontend**
- Build the frontend (`npm run build` produces `frontend/dist/`)
- Mount it in `main.py` via `StaticFiles` + catch-all route for SPA routing
- Single deployment on Render/Fly.io — one service, one domain
- Proxy config in `vite.config.ts` already routes `/api/*` to FastAPI

**Option B: Separate hosting**
- Frontend on Vercel (free tier, no CC)
- Backend on Render/Fly.io (free tier)
- CORS is already configured wide-open (`allow_origins=["*"]`)

Both are valid. Option A is simpler to deploy and manage for a portfolio project.

### Will the files I upload for RAG fit in the free tier space?

**Yes, comfortably for a portfolio project.** Here's the math:

| Item | Space |
|------|-------|
| Neon free tier | 512 MB (0.5 GB) |
| App data (users, auth, chat history, summaries) | ~30-50 MB |
| Remaining for documents + vectors | ~460 MB |
| Avg cost per chunk (1024-dim vector + text + metadata + index overhead) | ~6 KB |
| Total chunk capacity | ~75,000 chunks |
| Chunks per typical 500-page German law book (e.g., BGB) | ~200-500 |
| Law books that fit in free tier | ~150-375 |

**One catch: uploaded source files.** The original PDFs/TXTs are stored locally in `/uploads/` — that won't survive on Render/Fly.io's ephemeral filesystem (deletes on restart). You have two options:

| Option | Where | Free Tier | Best For |
|--------|-------|-----------|----------|
| **Cloudflare R2** | Object storage | 10 GB, no CC | Portable, fast |
| **Backblaze B2** | Object storage | 10 GB, no CC | Cheapest overage |
| **Store in Neon** | PostgreSQL BYTEA column | Uses 0.5 GB pool | Simple, no extra service |

For a portfolio project with ~10-20 uploaded documents (PDFs), even storing them in Neon is fine — each PDF averages ~2-5 MB, so 10-20 = 20-100 MB of the 512 MB pool.

---

## Services Overview

### Groq (LLM)

| Detail | Value |
|--------|-------|
| Signup | console.groq.com — no credit card |
| Recommended model | `llama-3.3-70b-versatile` (128K ctx, strong multilingual) |
| Alternative model | `llama-3.1-8b-instant` (faster, more quota-friendly) |
| Free rate limits | 30 req/min, 1,000 req/day, 500K tokens/day |
| LangChain package | `langchain-groq` → `ChatGroq` |
| Env var | `GROQ_API_KEY` |

### Cohere (Embeddings)

| Detail | Value |
|--------|-------|
| Signup | cohere.com — no credit card |
| Recommended model | `embed-multilingual-v3.0` (1024-dim, 100+ languages) |
| Free rate limits | 2,000 inputs/min for embed endpoint |
| LangChain package | `langchain-cohere` → `CohereEmbeddings` |
| Env var | `COHERE_API_KEY` |

### Neon (PostgreSQL + pgvector)

| Detail | Value |
|--------|-------|
| Signup | neon.com — no credit card |
| Free plan | 100 projects, 0.5 GB storage/project, 100 CU-hr/mo |
| pgvector | Built-in, `CREATE EXTENSION vector;` |
| Scale to zero | DB suspends after 5 min idle (ideal for free tier) |
| Env var | `NEON_DATABASE_URL` (PostgreSQL connection string) |

---

## Data Flow After Migration

```
User → FastAPI app serves frontend/dist/ (hosted on Render/Fly.io)
      ↓
  Groq API (LLM inference)
      ↓
  Cohere API (text → vector embeddings)
      ↓
  Cloudflare R2 (uploaded PDF/TXT source files — 10 GB free)
      ↓
  Neon PostgreSQL (single database — 0.5 GB free)
      ├── users, uploaded_files, auth
      ├── conversation_summaries, chat_history
      └── pgvector: document_embeddings (RAG vectors + text chunks)
```

---

## Files That Change

### 1. LLM Provider Swap (OpenAI → Groq)

| File | Change |
|------|--------|
| `ai_engine/services/ai_service.py:34-45` | `ChatOpenAI(...)` → `ChatGroq(model="llama-3.3-70b-versatile", groq_api_key=...)` |
| `ai_engine/services/agentic_ai_service.py:25-29` | Same swap |
| `ai_engine/services/legal_info_extractor.py:12-17` | Same swap |
| `ai_engine/services/ai_service.py:410-412` | `is_ai_configured()` → check `GROQ_API_KEY` instead of `OPENAI_API_KEY` |

### 2. Embedding Provider Swap (Ollama → Cohere)

| File | Change |
|------|--------|
| `ai_engine/db/vector_store.py:4-5` | Replace `from langchain_ollama import OllamaEmbeddings` with `from langchain_cohere import CohereEmbeddings` |
| `ai_engine/db/vector_store.py:12-17` | `get_embeddings_model()` returns `CohereEmbeddings(model="embed-multilingual-v3.0", cohere_api_key=...)` |

### 3. Vector Store Swap (FAISS → PGVectorStore)

| File | Change |
|------|--------|
| `ai_engine/db/vector_store.py` | Replace all FAISS functions with `PGVectorStore` + `PGEngine` from `langchain_postgres` |
| `ai_engine/services/rag_service.py:9,150-154` | Replace `get_documents_store()`/`save_documents_store()` with `PGVectorStore.add_documents()` |
| `backend/services/embedding_service.py:78-109` | Replace FAISS rebuild logic with `DELETE FROM document_embeddings WHERE file_id = ?` |

### 4. SQL Database Swap (SQLite → Neon PostgreSQL)

| File | Change |
|------|--------|
| `ai_engine/db/sqlite.py` | Replace SQLite `create_engine` with PostgreSQL async engine using `asyncpg` |
| `backend/db/api/sqlite.py` | Same — both become a shared PostgreSQL connection or separate schemas in same DB |
| `ai_engine/db/models.py` | `Base` import from new shared setup |
| `backend/db/api/models.py` | Same |
| `main.py:11-17` | Replace two SQLite engine inits with single PostgreSQL init |

### 5. File Storage (local → Cloudflare R2)

| File | Change |
|------|--------|
| `backend/services/file_storage.py` | New module: upload/download files from R2 instead of `/uploads/` directory |
| `backend/api/v1/routes_files.py` | Use R2 storage for file serving URLs |
| `.env.example` | Add `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME` |

### 6. Frontend Serving (FastAPI mounts built frontend)

| File | Change |
|------|--------|
| `main.py` | Add `from fastapi.staticfiles import StaticFiles` + mount `frontend/dist/` at `/` |
| `main.py` | Add catch-all SPA route to serve `index.html` for client-side routing |

### 7. Config & Dependencies

| File | Change |
|------|--------|
| `.env.example` | Add `GROQ_API_KEY`, `COHERE_API_KEY`, `NEON_DATABASE_URL`, `R2_*`; remove `OPENAI_API_KEY`, `OLLAMA_BASE_URL` |
| `requirements.txt` | Add `langchain-groq`, `langchain-cohere`, `langchain-postgres`, `asyncpg`, `boto3`; remove `langchain-ollama` |

### 6. Health/Config Check

| Route | File | Change |
|-------|------|--------|
| `GET /api/v1/chat/health` | `backend/api/v1/routes_chat.py:133-134` | Update `is_ai_configured()` response label |

---

## Migration Steps (in order)

1. **Install dependencies**
   ```bash
   pip install langchain-groq langchain-cohere langchain-postgres asyncpg psycopg[binary] boto3
   ```

2. **Set up Neon**
   - Sign up at neon.com — no credit card
   - Create a project
   - Copy the connection string (`postgresql://user:pass@ep-xxx.us-east-2.aws.neon.tech/dbname`)
   - Enable pgvector: `CREATE EXTENSION vector;`

3. **Set up Cloudflare R2** (for uploaded file storage)
   - Sign up at cloudflare.com — no credit card
   - Create an R2 bucket (public or presigned URL access)
   - Generate API token with read/write permissions
   - Add env vars: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`

4. **Replace SQLite → PostgreSQL**
   - Create a shared `backend/db/engine.py` with PostgreSQL configuration
   - Remove or slim the two separate `sqlite.py` files
   - Update `main.py` to initialize tables on the single engine
   - SQLAlchemy ORM code needs no schema changes — only the connection string changes

5. **Replace local file storage → R2**
   - Create `backend/services/file_storage.py` (upload, download, delete via boto3 S3-compatible API)
   - Update `routes_files.py` and `routes_admin.py` to use the new storage

6. **Replace FAISS → PGVectorStore**
   - Rewrite `ai_engine/db/vector_store.py`:
     - `get_embeddings_model()` returns `CohereEmbeddings`
     - `PGEngine.from_connection_string(url=NEON_DATABASE_URL)` creates the connection pool
     - `PGVectorStore.create(engine=engine, table_name="document_embeddings", embedding_service=embedding, vector_size=1024)` creates/connects the store
   - Update `rag_service.py` to call the new `PGVectorStore` methods
   - Update `embedding_service.py` to delete via SQL instead of FAISS rebuild

7. **Swap LLM provider**
   - Replace `ChatOpenAI` with `ChatGroq` in all 4 files
   - Keep temperature, max_retries, timeout settings equivalent
   - Update `is_ai_configured()` to check for `GROQ_API_KEY`

8. **Serve frontend from FastAPI**
   - Add `StaticFiles` mount in `main.py` for `frontend/dist/`
   - Add catch-all SPA route so `/chat`, `/admin`, etc. work on refresh

9. **Re-upload documents**
   - Delete old `faiss_index/` directory (incompatible embeddings)
   - Upload documents via admin endpoint → stored in R2 → embedded into Neon pgvector

10. **Deploy**
    - Host FastAPI app on Render (free tier) or Fly.io (free tier)
    - Set all env vars in deployment dashboard
    - No local Ollama, no local FAISS, no local SQLite needed

---

## Cost Analysis (Monthly)

| Service | Free Tier Cost | What You Get |
|---------|---------------|--------------|
| Groq | $0 | 1,000 req/day, 500K tokens/day |
| Cohere | $0 | 2,000 embeddings/min, trial key |
| Neon | $0 | 0.5 GB storage, 100 CU-hours |
| Cloudflare R2 | $0 | 10 GB storage, no CC |
| Render (hosting) | $0 | Web service, 512 MB RAM |
| **Total** | **$0** | |

If you ever need to scale beyond free limits:
- Groq Developer tier: pay-as-you-go (~$0.59/1M input tokens)
- Cohere production: pay-as-you-go ($4.00/1M tokens for Embed 4)
- Neon Launch: usage-based (~$15/mo typical)

---

## Potential Issues & Mitigations

| Issue | Mitigation |
|-------|-----------|
| Groq 1,000 req/day limit for agentic chat (agents make multiple calls per turn) | Use `llama-3.1-8b-instant` for simpler turns, save 70B for complex legal reasoning |
| Neon 0.5 GB storage limit with vectors + app data | Each 1024-dim vector ≈ 4 KB. 0.5 GB ≈ 125K vectors. With app overhead (~50 MB), still fits ~100 law books |
| Cohere trial key limits | If rate-limited, switch to `embed-multilingual-light-v3.0` (384-dim, 5x cheaper on quota) |
| Neon scale-to-zero cold start (5 min idle) | First request after idle adds ~1-2s latency. Fine for portfolio/demo |
| Rate limit 429 from Groq | Implement exponential backoff + request queue in the agent |
| Render free tier ephemeral filesystem | Uploaded files go to R2, not local disk — survives restarts |
| Render free tier sleeps after inactivity | Wake-up takes ~30s on first request. Use uptime monitor (e.g., cron-job.org free) to ping every 10 min |
