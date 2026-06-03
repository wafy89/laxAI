# Cloud Migration Plan: Free & Deployable AI Stack

> **Status update (Jun 2026):** LLM + structured output migration to Groq is **complete**. Embeddings stay on **Ollama (bge-m3)** running on the same VM as the app — no cloud embedding API needed. This doc tracks the remaining cloud migration: database, vector store, file storage, and hosting.

## Do I still need a vector DB when using local embeddings?

**Yes** — even if Ollama runs on the same machine, you still need:

1. **Storage** — to persist the document chunks alongside their vectors
2. **Indexing** — to build a searchable index (ANN/HNSW/IVFFlat) for fast retrieval
3. **Similarity search** — to find relevant documents at query time

All three are what a vector database does. The good news: with **pgvector** (a PostgreSQL extension), your SQL database and vector database can be the **same** instance — no extra service, API, or cost.

---

## Target Architecture (all free, all cloud, no credit card)

| Component | Before (local) | After (cloud) | Free Tier |
|-----------|----------------|---------------|-----------|
| **LLM** | OpenAI GPT-4o-mini (key expires) | **Groq** — Llama 3.3 70B ✅ | 30 RPM, 1,000 RPD, no CC |
| **Embeddings** | Ollama bge-m3 (local setup) | **Ollama bge-m3** on same cloud VM | $0 — runs on the same compute as the app |
| **SQL DB** | SQLite (two files: api.db, ai.db) | **Neon** PostgreSQL (single instance) | 0.5 GB, 100 CU-hr/mo, no CC |
| **Vector DB** | FAISS (local filesystem) | **Neon pgvector** (same DB as SQL) | Included in free plan |
| **File Storage** | Local `/uploads/` dir | **Cloudflare R2** | 10 GB, no CC |
| **Frontend** | Vite dev server | **FastAPI serves `frontend/dist/`** | Same service as backend |
| **Hosting** | Local machine | **Oracle Cloud free tier** (4 ARM cores, 24GB RAM) | Always-on, no sleep, no CC |

**No credit cards required for any service.** Groq, Neon, and Cloudflare require no payment info to sign up.

> **Note on hosting choice:** Oracle Cloud's free tier (4 ARM cores, 24GB RAM) is preferred over Render free tier because:
> - Render sleeps after 15 min idle (30s cold start)
> - Render doesn't allow installing Ollama alongside the app
> - Oracle Cloud gives you full VM control to run both FastAPI + Ollama

---

## Frequently Asked Questions

### Will the frontend be hosted alongside the backend?

✅ DECIDED — **Option A: FastAPI serves the frontend.** Single deployment on one VM — one service, one domain. Simpler to deploy and manage.

### Will the files I upload for RAG fit in the free tier space?

**Yes, comfortably for a portfolio project.** Here's the math:

| Item | Space |
|------|-------|
| Neon free tier | 512 MB (0.5 GB) |
| App data (users, auth, chat history, summaries) | ~30-50 MB |
| Remaining for documents + vectors | ~460 MB |
| Avg cost per chunk (bge-m3 1024-dim vector + text + metadata + index overhead) | ~6 KB |
| Total chunk capacity | ~75,000 chunks |
| Chunks per typical 500-page German law book | ~200-500 |
| Law books that fit in free tier | ~150-375 |

> **⚠️ TODO when switching embedding models:** If you ever switch from bge-m3 (1024-dim) to a different embedding model, recalculate `vector_size` and the chunk capacity math. The dimension change affects:
> - `PGVectorStore` creation in `vector_store.py` (must match the new model's output dimension)
> - per-chunk storage cost (lower dim = more chunks fit in free tier)
> - FAISS index recreation (must re-embed all documents with the new model)

**One catch: uploaded source files.** The original PDFs/TXTs are stored locally in `/uploads/` — that won't survive on VM restart if stored locally. ✅ DECIDED — **Cloudflare R2** (10 GB free, no CC).

For a portfolio project with ~10-20 uploaded documents (PDFs), R2's free tier is more than enough.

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

### Ollama (Embeddings) — stays on same VM

| Detail | Value |
|--------|-------|
| Setup | `apt install ollama && ollama pull bge-m3` on the cloud VM |
| Model | `bge-m3` (1024-dim, multilingual, strong on German) |
| Cost | $0 — runs on the same compute as the FastAPI app |
| Rate limits | None (local inference) |
| Latency | ~10-30ms (same machine, no network hop) |
| LangChain package | `langchain-ollama` → `OllamaEmbeddings` ✅ already installed |
| Env var | `OLLAMA_BASE_URL=http://localhost:11434` (already set) |
| Code change needed | **None** — `vector_store.py` already uses `OllamaEmbeddings` |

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
User → FastAPI app serves frontend/dist/ (hosted on Oracle Cloud free VM)
      ↓
  Groq API (LLM inference — cloud API)
      ↓
  Ollama bge-m3 (text → vector embeddings, 1024-dim — localhost:11434 on same VM)
      ↓
  Cloudflare R2 (uploaded PDF/TXT source files — 10 GB free)
      ↓
  Neon PostgreSQL (single database — 0.5 GB free)
      ├── public.users, public.uploaded_files (auth)
      ├── public.chat_sessions, public.conversation_summaries (AI)
      └── public.document_embeddings (pgvector)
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

### 2. Embeddings — No Change Needed 🟢

| Decision | Detail |
|----------|--------|
| Keep Ollama? | ✅ Yes — stays on the same cloud VM (no extra cost) |
| Code change? | **None** — `vector_store.py` already uses `OllamaEmbeddings(model="bge-m3")` |
| Config change? | Just ensure `OLLAMA_BASE_URL=http://localhost:11434` in `.env` on the cloud VM |
| Additional step | Install Ollama on the cloud VM: `apt install ollama && ollama pull bge-m3` |

### 3. Vector Store Swap (FAISS → PGVectorStore)

| File | Change |
|------|--------|
| `ai_engine/db/vector_store.py` | Replace all FAISS functions with `PGVectorStore` + `PGEngine` from `langchain_postgres` |
| `ai_engine/services/rag_service.py:9,150-154` | Replace `get_documents_store()`/`save_documents_store()` with `PGVectorStore.add_documents()` |
| `backend/services/embedding_service.py:78-109` | Replace FAISS rebuild logic with `DELETE FROM document_embeddings WHERE file_id = ?` |

> **Vector dimension:** bge-m3 outputs **1024-dim** vectors. When creating `PGVectorStore`, use `vector_size=1024`.

### 4. SQL Database Swap (SQLite → Neon PostgreSQL)

| File | Change |
|------|--------|
| `ai_engine/db/sqlite.py` | Replace SQLite engine with PostgreSQL sync engine (`psycopg2`). The `@retry_on_lock` decorator is SQLite-specific → remove or adapt for PostgreSQL deadlock detection |
| `backend/db/api/sqlite.py` | Same — replace SQLite engine with PostgreSQL |
| `ai_engine/db/models.py` | Update `Base` import to shared base |
| `backend/db/api/models.py` | Same |
| `main.py:11-18` | Replace two engine inits with single shared engine. Both `ApiBase` and `AiBase` share the same PostgreSQL engine |

> **Schema strategy:** ✅ DECIDED — **Option B: Single `public` schema.** Table names are already unique across the two layers (`users`, `uploaded_files`, `chat_sessions`, `conversation_summaries`, `user_facts`, `session_fact_exclusions`, `document_embeddings`, plus LangChain's `message_store`). No `schema=` param needed — simpler, fewer moving parts.
>
> **Sync vs async driver:** ✅ DECIDED — Stay on sync (`psycopg2`). Switching to `asyncpg` would require making every DB call async, which is a massive refactor.

### 5. File Storage (local → Cloudflare R2)

| File | Change |
|------|--------|
| `backend/services/file_storage.py` | **New module:** upload/download/delete from R2 via boto3 (S3-compatible API) |
| `backend/api/v1/routes_files.py` | Fetch file from R2 instead of local filesystem |
| `backend/api/v1/routes_admin.py` | Upload files to R2 instead of `/uploads/` |
| `backend/services/embedding_service.py` | Download from R2 → embed via Ollama → store vectors in pgvector |
| `.env.example` | Add `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME` |

### 6. Frontend Serving (FastAPI mounts built frontend)

| File | Change |
|------|--------|
| `main.py` | Add `from fastapi.staticfiles import StaticFiles` + mount `frontend/dist/` at `/` |
| `main.py` | Add catch-all SPA route to serve `index.html` for client-side routing |

### 7. Config & Dependencies

| File | Change |
|------|--------|
| `.env.example` | Add `NEON_DATABASE_URL`, `R2_*`, `CORS_ORIGIN`; remove `OPENAI_API_KEY`, `LANGFUSE_*`; keep `OLLAMA_BASE_URL` |
| `requirements.txt` | Add `langchain-postgres`, `psycopg2-binary`, `boto3`; remove `faiss-cpu` (keep `langchain-ollama`) |

### 8. Health/Config Check

| Route | File | Change |
|-------|------|--------|
| `GET /api/v1/chat/health` | `backend/api/v1/routes_chat.py:133-134` | Update `is_ai_configured()` to check for `GROQ_API_KEY` |

---

## Token Cost Tracking — Per Scope

The app already tracks token usage for **Groq LLM calls**. When migrating to cloud, some scopes may add costs — track them appropriately:

| Scope | Cost in Cloud? | Tracked Now? | Action |
|-------|---------------|-------------|--------|
| **LLM** (Groq) | ✅ per-token | ✅ Already tracked via `record_usage` | No change |
| **Embeddings** (Ollama) | ❌ $0 (local on VM) | ❌ Not needed | No action — local inference costs nothing |
| **Vector store** (pgvector) | ✅ included in Neon free tier | ❌ Not token-based | No action — covered by Neon's free CU-hours |
| **File storage** (R2) | ✅ per-GB/request | ❌ Not token-based | Track via R2 dashboard, not `TokenUsage` model |
| **DB** (Neon) | ✅ per-hour (CU) | ❌ Not token-based | Use Neon dashboard, not `TokenUsage` model |
| **Embeddings** → **Cloud API** (future switch) | ✅ per-token | ❌ Not yet | Add `record_usage` then — cloud APIs return token counts in response |

> **Rule of thumb:** The existing `TokenUsage` model is designed for **LLM token costs** (prompt + completion). For non-token costs (storage, DB compute, API calls), use the provider's built-in monitoring instead — or add a separate `CostLog` table later if needed.

---

## Additional Migration Concerns

### Multi-Process State (Critical for Oracle VM / Render)

**`ai_engine/agent/tools/file_tools.py`** stores uploaded file content in a module-level dict `_session_files`. This is in-memory per process. On a VM with multiple workers (or after a restart), this state is lost.

**Fix:** Move file content to a persistent store:
- Store in the chat session's message history (prepended to user message, which is already persisted in SQL via `SQLChatMessageHistory`)
- Or store in a new DB column on `chat_sessions`
- The agent can re-read the file content from history instead of from `_session_files`

The current code already prepends `[Uploaded File Content]\n{file_context}\n\n[User Message]\n{prompt}` to the user message before saving to history (`ai_service.py:246-250`, `agentic_ai_service.py:67-69`). So the file content IS already persisted in chat history. The `file_tools.py` state is just an optimization — if it's empty, the agent can still find the content in the conversation history.

### CORS for Production

Currently `allow_origins=["*"]` in `main.py:32`. For production with Option A (FastAPI serves frontend), the frontend and backend are on the same origin, so CORS can be tightened:
```python
allow_origins=[os.getenv("CORS_ORIGIN", "https://your-app.oraclecloud.com")]
```
For Option B (separate frontend/backend), keep wide-open but restrict to the frontend domain.

### Structured Output Fallback ✅ DONE

All three structured-output functions (`normalize_response_contract`, `refine_needed_info_questions`, `precheck_needed_info_intake`) now use `_invoke_parse_json()` — a shared helper that calls `llm.invoke(prompts, response_format={"type": "json_object"})` and parses the result with `json.loads()`. Zero OpenAI dependency, works with any text-returning provider.

### Agentic Flow + Groq Rate Limits

The agent has `max_iterations=10` in `main_agent.py:47`. Each iteration is a separate LLM call. So 1 user request = up to 10 Groq API calls.

With 1,000 req/day limit at Groq:
- ~100 user conversations per day (assuming agent uses ~10 tool calls each)
- For simpler queries (no tool calls), ~1,000 conversations/day

**Mitigations:**
- Use `llama-3.1-8b-instant` (faster, no rate limit difference) for non-legal queries
- The agent's `search_german_legal_documents` tool is the main driver of multi-step chains

### Ollama on the Cloud VM

Installation steps for the Oracle Cloud free VM:
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull bge-m3
systemctl enable ollama  # auto-start on boot
```

Expected resource usage:
- bge-m3 model size: ~1.2 GB disk
- RAM usage while serving: ~500 MB
- CPU usage: low (embedding is typically infrequent — only on admin file upload)

The Oracle Cloud free tier (4 ARM cores, 24GB RAM) handles this comfortably.

### Cold Start Times

| Service | Cold Start | Mitigation |
|---------|-----------|------------|
| **Oracle Cloud VM** | ~0s (always-on) | No mitigation needed — VM runs 24/7 on free tier |
| **Neon scale-to-zero** | ~1-2s after 5 min idle | First query of the session adds latency |
| **Ollama on VM** | ~2-3s if model not cached | bge-m3 stays in RAM after first load |

Unlike Render, Oracle Cloud's free tier does NOT sleep — no 30s cold start.

### `@retry_on_lock` Decorator

Currently used by `summarization_service.py`. This decorator catches `OperationalError` with `"database is locked"` — which is a SQLite-specific error. PostgreSQL has different contention patterns (`deadlock detected`, `serialization failure`).

After migration to PostgreSQL:
- Option A: Remove the decorator entirely (PostgreSQL handles concurrency natively)
- Option B: Adapt to catch `sqlalchemy.exc.OperationalError` generally (not just "database is locked")

### Usage Controls (Rate Limiting & Spend Protection)

None of the free APIs (Groq, Neon) auto-stop you if you exceed their free tier — they just return 429 errors. To avoid surprises:

**What to implement before public deployment:**

| API | Limit | Protection Strategy |
|-----|-------|--------------------|
| **Groq** (LLM) | 30 RPM, ~1,000 req/day | Per-user rate limiter: max **20 req/hr** per user (allows ~20 conversations/day). Global: max **50 req/5min** across all users. Agentic calls count more (up to 10 sub-calls per user message). |
| **Ollama** (embeddings) | None (local) | No rate limit needed — runs on localhost |
| **Neon** (DB) | 100 CU-hr/mo | No action needed — Neon suspends the DB when compute hours run out (graceful degradation, no charges). |
| **Cloudflare R2** | 10 GB storage | No action needed — 10 GB is plenty for a portfolio. |

**Implementation approach:**

1. **Add `backend/services/rate_limiter.py`** — simple in-memory token bucket per user (resets on restart, which is fine for a portfolio). For production, use Redis, but in-memory is sufficient for single-process deployment.

   ```python
   from collections import defaultdict
   import time

   class RateLimiter:
       def __init__(self, max_requests: int, window_seconds: int):
           self.max_requests = max_requests
           self.window = window_seconds
           self.buckets: dict[str, list[float]] = defaultdict(list)

       def check(self, key: str) -> bool:
           now = time.time()
           window_start = now - self.window
           self.buckets[key] = [t for t in self.buckets[key] if t > window_start]
           if len(self.buckets[key]) >= self.max_requests:
               return False
           self.buckets[key].append(now)
           return True

   chat_limiter = RateLimiter(max_requests=20, window_seconds=3600)  # 20 req/hr per user
   global_limiter = RateLimiter(max_requests=50, window_seconds=300)  # 50 req/5min global
   ```

2. **Add dependency to `backend/core/auth.py` or a new `backend/core/deps.py`:**
   ```python
   def rate_limit(current_user = Depends(get_current_active_user)):
       if not chat_limiter.check(current_user.id):
           raise HTTPException(status_code=429, detail="Rate limit exceeded. You can send 20 messages per hour.")
       if not global_limiter.check("global"):
           raise HTTPException(status_code=429, detail="Service is busy. Try again in a few minutes.")
   ```

3. **Wire into chat routes** — add `Depends(rate_limit)` to `POST /api/v1/chat/` and `POST /api/v1/chat/agentic`.

**Graceful degradation when limits hit:**
- Return HTTP 429 with a clear message: "You've reached the free tier limit. Try again in X minutes."
- Do NOT silently fail or return bad responses — the frontend already handles 4xx errors via Axios interceptor.

**Why not just rely on API-level 429s?**
- Groq's 1,000 req/day is shared across all users — one heavy user could drain the entire daily budget
- Per-user limits ensure fair sharing and prevent one person from taking down the service

---

## Migration Steps (in order)

1. **Set up Oracle Cloud free VM**
   - Sign up at oracle.com/cloud/free — no credit card
   - Create an Ampere A1 instance (4 ARM cores, 24GB RAM)
   - Set up SSH and install Python + dependencies

2. **Install Ollama on the VM**
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ollama pull bge-m3
   systemctl enable ollama
   ```
   - Verify: `ollama list` shows bge-m3
   - Test: `curl http://localhost:11434/api/embeddings -d '{"model":"bge-m3","prompt":"test"}'`

3. **Set up Neon**
   - Sign up at neon.com — no credit card
   - Create a project
   - Copy the connection string (`postgresql://user:pass@ep-xxx.us-east-2.aws.neon.tech/dbname`)
   - Enable pgvector: `CREATE EXTENSION vector;`

4. **Set up Cloudflare R2** (for uploaded file storage)
   - Sign up at cloudflare.com — no credit card
   - Create an R2 bucket (public or presigned URL access)
   - Generate API token with read/write permissions
   - Add env vars: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`

5. **Install cloud dependencies**
   ```bash
   pip install langchain-postgres psycopg2-binary boto3
   pip uninstall faiss-cpu  # remove local-only
   ```

6. **Replace SQLite → PostgreSQL**
   - Create a shared `backend/db/engine.py` with PostgreSQL + `psycopg2`
   - Remove the two separate `sqlite.py` files (move `get_db` into shared engine)
   - Both `ApiBase` and `AiBase` use the same PostgreSQL engine
   - Single `public` schema — table names are already unique
   - Remove `@retry_on_lock` decorators (PostgreSQL handles concurrency natively)
   - Update `main.py` — single engine init, no ALTER TABLE migrations

7. **Replace FAISS → PGVectorStore**
   - Rewrite `ai_engine/db/vector_store.py`:
     - `get_embeddings_model()` stays as `OllamaEmbeddings(model="bge-m3")`
     - `PGEngine.from_connection_string(url=NEON_DATABASE_URL)` creates the pool
     - `PGVectorStore.create(engine=engine, table_name="document_embeddings", embedding_service=embedding, vector_size=1024)` — bge-m3 is 1024-dim
   - `embedding_service.py` — delete via `DELETE FROM document_embeddings WHERE file_id = ?`

8. **Replace local file storage → R2**
   - New `backend/services/file_storage.py` (upload/download/delete via boto3)
   - Update `routes_admin.py` to upload to R2
   - Update `routes_files.py` to stream from R2
   - Update `embedding_service.py` to download from R2 before embedding

9. **Fix in-memory state (`file_tools.py`)**
   - The `_session_files` dict is lost on restart
   - File content is already in chat history — update agent tools to read from `SQLChatMessageHistory`

10. **Serve frontend from FastAPI**
    - Add `StaticFiles` mount in `main.py` for `frontend/dist/`
    - Add catch-all SPA route for client-side routing

11. **Configure deployment**
    - Create `Dockerfile` (multi-stage: node build → python runtime)
    - Create systemd service file for auto-restart
    - Set env vars: `NEON_DATABASE_URL`, `GROQ_API_KEY`, `SECRET_KEY`, `R2_*`, `OLLAMA_BASE_URL`, `CORS_ORIGIN`

12. **Re-upload documents**
    - Delete old `faiss_index/` directory
    - Upload via admin endpoint → stored in R2 → embedded via Ollama → stored in Neon pgvector

13. **Deploy & monitor**
    - Deploy on Oracle Cloud VM
    - Set up systemd to auto-restart the FastAPI service
    - No local SQLite, FAISS, or separate embedding service needed

---

## Cost Analysis (Monthly)

| Service | Free Tier Cost | What You Get |
|---------|---------------|--------------|
| Oracle Cloud VM | $0 | 4 ARM cores, 24GB RAM, 200GB storage, always-on |
| Groq | $0 | 1,000 req/day, 500K tokens/day |
| Ollama (bge-m3) | $0 | Runs on the same VM — unlimited embeddings |
| Neon | $0 | 0.5 GB storage, 100 CU-hours |
| Cloudflare R2 | $0 | 10 GB storage, no CC |
| **Total** | **$0** | |

If you ever need to scale beyond free limits:
- Oracle Cloud paid: ~$10-20/mo for more powerful VM
- Groq Developer tier: pay-as-you-go (~$0.59/1M input tokens)
- Neon Launch: usage-based (~$15/mo typical)

---

## Potential Issues & Mitigations

| Issue | Mitigation |
|-------|-----------|
| Groq 1,000 req/day limit for agentic chat | Use `llama-3.1-8b-instant` for simpler turns, save 70B for complex legal reasoning |
| Ollama fails to install on VM | Use Docker: `docker run -d -p 11434:11434 ollama/ollama && ollama pull bge-m3` |
| bge-m3 RAM usage (~500MB) on VM | Oracle Cloud free tier has 24GB — plenty of headroom |
| Neon 0.5 GB storage limit with vectors + app data | Each 1024-dim vector ≈ 6 KB. 0.5 GB ≈ 75K vectors. With app overhead (~50 MB), still fits ~130 law books |
| Neon scale-to-zero cold start (5 min idle) | First request after idle adds ~1-2s latency. Fine for portfolio/demo |
| Rate limit 429 from Groq | Implement exponential backoff + request queue in the agent |
| VM ephemeral filesystem on restart | Uploaded files go to R2, not local disk — survives restarts |
| In-memory `_session_files` lost on restart | File content already persisted in chat history — update `file_tools.py` to read from history |
| `@retry_on_lock` catches wrong error on PostgreSQL | Remove decorator (PostgreSQL handles concurrency natively) or adapt for `serialization_failure` |
| `load_dotenv()` in multiple files (auth.py, main.py) | Harmless but redundant. Keep only in `main.py` |
| No API spend protection built in | Implement per-user rate limiter (20 req/hr) + global limiter (50 req/5min). Returns HTTP 429 with clear message. See "Usage Controls" section above. |
