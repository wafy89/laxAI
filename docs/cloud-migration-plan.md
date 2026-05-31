# Cloud Migration Plan: Free & Deployable AI Stack

> **Status update (May 2026):** LLM + structured output migration to Groq is **complete**. The project now runs entirely on Groq (Llama 3.3 70B) with manual JSON parsing — no OpenAI dependency remains. This doc tracks the remaining cloud migration: embeddings, database, vector store, file storage, and hosting.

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
| **LLM** | OpenAI GPT-4o-mini (key expires) | **Groq** — Llama 3.3 70B ✅ | 30 RPM, 1,000 RPD, no CC |
| **Embeddings** | Ollama bge-m3 (local setup) | **Google Gemini** — embedding-001 | 1,500 req/day, 1,500 req/min, truly free no CC |
| **SQL DB** | SQLite (two files: api.db, ai.db) | **Neon** PostgreSQL (single instance) | 0.5 GB, 100 CU-hr/mo, no CC |
| **Vector DB** | FAISS (local filesystem) | **Neon pgvector** (same DB as SQL) | Included in free plan |
| **File Storage** | Local `/uploads/` dir | **Cloudflare R2** | 10 GB, no CC |
| **Frontend** | Vite dev server | **FastAPI serves `frontend/dist/`** | Same service as backend |
| **Hosting** | Local machine | **Render** / **Fly.io** | Free tier available |

**No credit cards required for any service.** Groq, Gemini, and Neon require no payment info to sign up.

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
| Chunks per typical 500-page German law book | ~200-500 |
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
| Free rate limits | 2,000 inputs/min for embed endpoint (trial — 30 days) |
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

### 1. LLM Provider Swap (OpenAI → Groq) ✅ DONE

| File | Change |
|------|--------|
| `ai_engine/services/ai_service.py:34-46` | `ChatOpenAI(...)` → `ChatGroq(model="llama-3.3-70b-versatile")` |
| `ai_engine/services/agentic_ai_service.py:25-29` | Same swap |
| `ai_engine/services/legal_info_extractor.py:12-17` | Same swap |
| `ai_engine/services/ai_service.py:410-412` | `is_ai_configured()` → `GROQ_API_KEY` |
| All `ai_service.py` structured output calls | Replaced `with_structured_output()` with `_invoke_parse_json()` — manual JSON parsing via `llm.invoke(prompts, response_format={"type": "json_object"})` + `json.loads()`. Works with any provider, no OpenAI dependency. |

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
| `ai_engine/db/sqlite.py` | Replace SQLite engine with PostgreSQL sync engine (`psycopg2`). The `@retry_on_lock` decorator is SQLite-specific → remove or adapt for PostgreSQL deadlock detection |
| `backend/db/api/sqlite.py` | Same — replace SQLite engine with PostgreSQL |
| `ai_engine/db/models.py` | Update `Base` import to shared base |
| `backend/db/api/models.py` | Same |
| `main.py:11-18` | Replace two engine inits with single shared engine. Both `ApiBase` and `AiBase` share the same PostgreSQL engine |

> **Schema strategy:** Two approaches:
> - **Option A (recommended):** Different schema names in same DB (`api` and `ai`). Tables become `api.users`, `api.uploaded_files`, `ai.chat_sessions`, etc. Requires `schema=...` in `__table_args__`.
> - **Option B:** Keep all tables in `public` schema with unique names. Simpler but no logical separation.
>
> **Sync vs async driver:** Current codebase uses sync SQLAlchemy throughout. Stay on sync (`psycopg2`) — switching to `asyncpg` would require making every DB call async, which is a massive refactor.

### 5. File Storage (local → Cloudflare R2)

| File | Change |
|------|--------|
| `backend/services/file_storage.py` | **New module:** upload/download/delete from R2 via boto3 (S3-compatible API) |
| `backend/api/v1/routes_files.py` | Fetch file from R2 instead of local filesystem |
| `backend/api/v1/routes_admin.py` | Upload files to R2 instead of `/uploads/` |
| `backend/services/embedding_service.py` | Download from R2 → embed → store vectors in pgvector |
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
| `requirements.txt` | Add `langchain-groq`, `langchain-cohere`, `langchain-postgres`, `psycopg2-binary`, `boto3`; remove `langchain-ollama` |

### 8. Health/Config Check

| Route | File | Change |
|-------|------|--------|
| `GET /api/v1/chat/health` | `backend/api/v1/routes_chat.py:133-134` | Update `is_ai_configured()` to check for `GROQ_API_KEY` |

---

## Additional Migration Concerns

### Multi-Process State (Critical for Render/Fly.io)

**`ai_engine/agent/tools/file_tools.py`** stores uploaded file content in a module-level dict `_session_files`. This is in-memory per process. On Render/Fly.io with multiple workers (or after a restart), this state is lost.

**Fix:** Move file content to a persistent store:
- Store in the chat session's message history (prepended to user message, which is already persisted in SQL via `SQLChatMessageHistory`)
- Or store in a new DB column on `chat_sessions`
- The agent can re-read the file content from history instead of from `_session_files`

The current code already prepends `[Uploaded File Content]\n{file_context}\n\n[User Message]\n{prompt}` to the user message before saving to history (`ai_service.py:246-250`, `agentic_ai_service.py:67-69`). So the file content IS already persisted in chat history. The `file_tools.py` state is just an optimization — if it's empty, the agent can still find the content in the conversation history.

### CORS for Production

Currently `allow_origins=["*"]` in `main.py:32`. For production with Option A (FastAPI serves frontend), the frontend and backend are on the same origin, so CORS can be tightened:
```python
allow_origins=[os.getenv("CORS_ORIGIN", "https://your-app.onrender.com")]
```
For Option B (separate frontend/backend), keep wide-open but restrict to the frontend domain.

### Structured Output Fallback ✅ DONE

All three structured-output functions (`normalize_response_contract`, `refine_needed_info_questions`, `precheck_needed_info_intake`) now use `_invoke_parse_json()` — a shared helper that calls `llm.invoke(prompts, response_format={"type": "json_object"})` and parses the result with `json.loads()`. Zero OpenAI dependency, works with any text-returning provider.

### Embedding Provider (Ollama → Gemini)

**Target:** Replace Ollama's `bge-m3` (local) with Google Gemini's `embedding-001` (free API, 1,500 req/day, no credit card).

**What to change:**
| File | Change |
|------|--------|
| `ai_engine/db/vector_store.py:4-5` | Replace `from langchain_ollama import OllamaEmbeddings` with `from langchain_google_genai import GoogleGenerativeAIEmbeddings` |
| `ai_engine/db/vector_store.py:12-17` | `get_embeddings_model()` returns `GoogleGenerativeAIEmbeddings(model="models/embedding-001")` |
| `requirements.txt` | Add `langchain-google-genai`; remove `langchain-ollama` if no longer needed for anything else |

**Why Gemini over Cohere:**
- No trial expiry — genuinely free tier, not 30-day trial
- 768-dim output works with pgvector
- No credit card required to sign up

### Agentic Flow + Groq Rate Limits

The agent has `max_iterations=10` in `main_agent.py:47`. Each iteration is a separate LLM call. So 1 user request = up to 10 Groq API calls.

With 1,000 req/day limit at Groq:
- ~100 user conversations per day (assuming agent uses ~10 tool calls each)
- For simpler queries (no tool calls), ~1,000 conversations/day

**Mitigations:**
- Use `llama-3.1-8b-instant` (faster, no rate limit difference) for non-legal queries
- The agent's `search_german_legal_documents` tool is the main driver of multi-step chains

### Cold Start Times

| Service | Cold Start | Mitigation |
|---------|-----------|------------|
| **Render free tier** | ~30s after 15 min idle | Use cron-job.org (free) to ping every 10 min |
| **Neon scale-to-zero** | ~1-2s after 5 min idle | First query of the session adds latency |
| **Fly.io free tier** | ~500ms (always-on for first 3 VMs) | Better cold start but fewer free resources |

Render's free sleep behavior is the biggest UX issue. For a demo, it's acceptable — there's always an initial 30s wait.

### `@retry_on_lock` Decorator

Currently used by `summarization_service.py`. This decorator catches `OperationalError` with `"database is locked"` — which is a SQLite-specific error. PostgreSQL has different contention patterns (`deadlock detected`, `serialization failure`).

After migration to PostgreSQL:
- Option A: Remove the decorator entirely (PostgreSQL handles concurrency natively)
- Option B: Adapt to catch `sqlalchemy.exc.OperationalError` generally (not just "database is locked")

---

## Migration Steps (in order)

1. **Install dependencies**
   ```bash
   pip install langchain-groq langchain-cohere langchain-postgres psycopg2-binary boto3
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
   - Keep sync `psycopg2` driver (not asyncpg — would require too much refactoring)
   - Remove or slim the two separate `sqlite.py` files
   - Decide on schema strategy (shared `public` schema vs separate `api`/`ai` schemas)
   - Update `main.py` to initialize both model bases on the single engine
   - Remove `@retry_on_lock` decorators (or adapt for PostgreSQL)
   - SQLAlchemy ORM code needs no schema changes — only the connection string changes

5. **Replace local file storage → R2**
   - Create `backend/services/file_storage.py` (upload, download, delete via boto3 S3-compatible API)
   - Update `routes_files.py` and `routes_admin.py` to use the new storage
   - Update `embedding_service.py` to read from R2 when embedding

6. **Fix in-memory state (`file_tools.py`)**
   - The `_session_files` dict won't survive restarts or multi-worker deployments
   - The file content is already persisted in chat history (prepended to user message)
   - Update the agent tools to read file content from `SQLChatMessageHistory` instead of the in-memory dict
   - Or simply have the agent read the file from the chat history context

7. **Replace FAISS → PGVectorStore**
   - Rewrite `ai_engine/db/vector_store.py`:
     - `get_embeddings_model()` returns `CohereEmbeddings`
     - `PGEngine.from_connection_string(url=NEON_DATABASE_URL)` creates the connection pool
     - `PGVectorStore.create(engine=engine, table_name="document_embeddings", embedding_service=embedding, vector_size=1024)` creates/connects the store
   - Update `rag_service.py` to call the new `PGVectorStore` methods
   - Update `embedding_service.py` to delete via SQL instead of FAISS rebuild

8. ~~**Swap LLM provider**~~ ✅ DONE
   - `ChatOpenAI` → `ChatGroq` in 4 files
   - `with_structured_output()` → `_invoke_parse_json()` (manual JSON parsing)
   - `is_ai_configured()` checks `GROQ_API_KEY`
   - All Llama 3.3 70B, extractor uses 8B for speed

9. **Serve frontend from FastAPI**
   - Add `StaticFiles` mount in `main.py` for `frontend/dist/`
   - Add catch-all SPA route so `/chat`, `/admin`, etc. work on refresh

10. **Re-upload documents**
    - Delete old `faiss_index/` directory (incompatible embeddings)
    - Upload documents via admin endpoint → stored in R2 → embedded into Neon pgvector

11. **Deploy**
    - Host FastAPI app on Render (free tier) or Fly.io (free tier)
    - Set all env vars in deployment dashboard
    - Set up cron-job.org ping to prevent Render sleep
    - No local Ollama, no local FAISS, no local SQLite needed

---

## Cost Analysis (Monthly)

| Service | Free Tier Cost | What You Get |
|---------|---------------|--------------|
| Groq | $0 | 1,000 req/day, 500K tokens/day |
| Gemini | $0 | 1,500 req/day, truly free (no trial expiry) |
| Neon | $0 | 0.5 GB storage, 100 CU-hours |
| Cloudflare R2 | $0 | 10 GB storage, no CC |
| Render (hosting) | $0 | Web service, 512 MB RAM |
| **Total** | **$0** | |

If you ever need to scale beyond free limits:
- Groq Developer tier: pay-as-you-go (~$0.59/1M input tokens)
- Gemini production: pay-as-you-go (~$0.02/1K embedding requests)
- Neon Launch: usage-based (~$15/mo typical)

---

## Potential Issues & Mitigations

| Issue | Mitigation |
|-------|-----------|
| Groq 1,000 req/day limit for agentic chat | Use `llama-3.1-8b-instant` for simpler turns, save 70B for complex legal reasoning |
| ~~Groq doesn't support `with_structured_output()`~~ ✅ | `_invoke_parse_json()` uses `response_format="json_object"` + manual `json.loads()` — no OpenAI needed |
| Gemini free tier (1,500 req/day) reached | Use `text-embedding-3-small` (OpenAI) or `gte-large` (HuggingFace in-process) as emergency fallback |
| Neon 0.5 GB storage limit with vectors + app data | Each 1024-dim vector ≈ 4 KB. 0.5 GB ≈ 125K vectors. With app overhead (~50 MB), still fits ~100 law books |
| Neon scale-to-zero cold start (5 min idle) | First request after idle adds ~1-2s latency. Fine for portfolio/demo |
| Rate limit 429 from Groq | Implement exponential backoff + request queue in the agent |
| Render free tier ephemeral filesystem | Uploaded files go to R2, not local disk — survives restarts |
| Render free tier sleeps after 15 min inactivity | Wake-up takes ~30s on first request. Use cron-job.org free to ping every 10 min |
| In-memory `_session_files` lost on restart | File content already persisted in chat history — update `file_tools.py` to read from history |
| Multi-worker file state inconsistency | `_session_files` is per-process. See above — read from persistent history instead |
| `@retry_on_lock` catches wrong error on PostgreSQL | Remove decorator (PostgreSQL handles concurrency natively) or adapt for `serialization_failure` |
| `load_dotenv()` in multiple files (auth.py, main.py) | Harmless but redundant. Keep only in `main.py` |
