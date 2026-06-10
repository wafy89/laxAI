# Performance Refactor Plan

## Root Cause: Remote Neon PostgreSQL

The app uses **Neon PostgreSQL** (serverless Postgres) hosted on **AWS us-east-1**. Every DB query is a network round-trip to us-east-1 (~100-300ms). The architecture compounds this by opening a **new `SessionLocal()` per function call** instead of sharing a single session per request. This affects all endpoints — admin panel included — not just LLM-heavy ones.

### Why Admin Panel Is Slow (No LLM Involved)
Take `GET /admin/models` as an example:
1. `get_current_admin_user` → validates JWT, queries `users` table (DB round-trip #1)
2. `get_active_models()` in `llm_factory.py:70` → opens **another** `SessionLocal()` → queries `AppConfig` table (DB round-trip #2)
Total: **2 round-trips to us-east-1** for a simple model list. Same pattern applies to `/admin/files`, `/admin/cost-summary`, etc.

### Estimated Round-Trips Per Endpoint
| Endpoint | DB Sessions Opened | Round-Trips |
|----------|-------------------|-------------|
| `GET /admin/files` | 1 | 1 |
| `GET /admin/models` | 2 | 2 |
| `POST /admin/upload` | 2+ | 2+ |
| `GET /admin/cost-summary` | 2 | 2 |
| `POST /chat` (legacy, no RAG) | 4-6 | 6-8 |
| `POST /chat` (agentic) | 5-8 | 8-12 |

At ~150ms per round-trip, admin endpoints take 150-300ms (feels sluggish), and chat endpoints take 900-1800ms just for DB — before any LLM call.

## Severity Legend
- **CRITICAL** — Blocks the event loop, adds 2-10s latency per request
- **HIGH** — Significant slowdown or wasted resources
- **MEDIUM** — Noticeable under load
- **LOW** — Minor, fix when convenient

---

## 0. [ROOT CAUSE] Remote DB Latency — Every Query Hits us-east-1

### 0.1 [CRITICAL] Each function opens its own `SessionLocal()` to remote Neon
**Files:** `fact_service.py`, `session_service.py`, `cost_tracker.py`, `summarization_service.py`, `chat_history_service.py`, `routes_admin.py`
**Problem:** A single admin request like `GET /models` calls `get_active_models()` which opens `SessionLocal()`, queries, closes. A chat request might open 5-10 separate sessions. Each session:
- Opens a TCP connection (or pulls from Neon pool)
- Sends query over the internet to us-east-1
- Waits for result
- Closes

With ~150ms latency to us-east-1, even a simple `SELECT` query feels slow. Admin panel (no LLM) still feels sluggish because every list/view operation makes one or more round trips.
**Fix:** Consolidate to a single DB session per request using FastAPI's `Depends(get_db)`. All service functions should accept `db: Session` as a parameter rather than creating their own `SessionLocal()`.

### 0.2 [MEDIUM] Connection pool too small for separate-session architecture
**File:** `backend/db/engine.py:14-19`
**Problem:** `pool_size=5, max_overflow=10` means max 15 connections. With each request opening 5-10 sessions, 2-3 concurrent requests can exhaust the pool, causing others to wait for connections.
**Fix:** Increase pool size, or (better) reduce sessions-per-request to 1 (see 0.1).

### 0.3 [HIGH] `SQLChatMessageHistory` uses raw engine connection, not session
**File:** `ai_engine/services/chat_history_service.py:11-17`
**Problem:** `get_message_history()` creates `SQLChatMessageHistory(connection=_engine)` — this bypasses `SessionLocal` entirely and grabs a raw connection from the pool. Every time messages are loaded or saved, it takes a connection from the same small pool.
**Fix:** Rewrite to use an ORM-backed message store or pass `SessionLocal` connections.

---

## 1. Backend — Event Loop Blocking

### 1.1 [CRITICAL] `process_chat()` is synchronous, blocking async event loop
**File:** `ai_engine/services/ai_service.py:217`
**Problem:** `process_chat()` is an `async` function but calls synchronous `llm.invoke()` (line 329), `resolve_session_summary()` (line 238), `retrieve_context_docs()` (line 253), and all precheck/normalize/refine LLM calls synchronously. These block the entire event loop for 3-10 seconds, preventing the server from handling any other requests.
**Fix:** Wrap all blocking calls in `asyncio.to_thread()`:
- `await asyncio.to_thread(resolve_session_summary, user_id, session_id)`
- `await asyncio.to_thread(retrieve_context_docs, prompt.strip(), 3)`
- `await asyncio.to_thread(chat_llm.invoke, context)`
- All `precheck_needed_info_intake`, `refine_needed_info_questions`, `normalize_response_contract` calls

### 1.2 [CRITICAL] `resolve_session_summary()` runs 2 DB + 1 LLM call before main chat
**File:** `ai_engine/services/ai_service.py:238`
**File:** `ai_engine/services/fact_service.py`
**Problem:** Called synchronously on every request before the main LLM response. It:
1. `_load_facts(user_id)` — DB query for all user facts
2. `get_session_exclusions(session_id, user_id)` — another DB query
3. If facts exist: calls `build_summary_from_facts()` → `get_extractor_llm().invoke()` — an LLM call
Adds +1-3s latency before the main chat even starts.
**Fix:** Move to `asyncio.to_thread()`; consider caching the summary per-session until facts/exclusions change.

### 1.3 [CRITICAL] Needs-info flow makes 2-4 sequential LLM calls
**File:** `ai_engine/services/ai_service.py:268-387`
**Problem:** When the LLM returns `[NEEDS_INFO]`, the flow can make up to 4 synchronous LLM calls:
1. `precheck_needed_info_intake` (intake gate, line 268)
2. `chat_llm.invoke(context)` (main chat, line 329)
3. `normalize_response_contract` (normalize, line 344/357/379)
4. `refine_needed_info_questions` (refine, line 277/347/360/373/383)
Each takes 0.5-3s. Total worst-case: ~8s of sequential blocking.
**Fix:** 
- Make all LLM calls async via `asyncio.to_thread()`
- Combine normalize + refine into a single LLM call with a combined prompt
- Skip refine call if intake gate already produced refined questions

---

## 2. Backend — Duplicate / Wasted Work

### 2.1 [CRITICAL] RAG retrieval runs twice in agentic flow
**File:** `ai_engine/agent/core/main_agent.py:196-200`
**Problem:** When the agent invokes the `search_german_legal_documents` tool, it runs RAG. Then after the agent finishes, `retrieve_context_docs()` is called again with the same query. Double retrieval = 2x latency + 2x embedding cost.
**Fix:** Cache retrieval results per query within the request scope, or skip the post-agent retrieval if the tool was already called.

### 2.2 [MEDIUM] `get_session()` called twice per request
**File:** `backend/api/v1/routes_chat.py:189`
**Problem:** `_resolve_session()` calls `_validate_session_access()` → `get_session()` (DB query), then line 189 calls `get_session(resolved_session_id)` again. Two separate DB round trips.
**Fix:** Return the session object from `_resolve_session()` and reuse it.

### 2.3 [MEDIUM] `touch_session()` DB write on every request
**File:** `backend/api/v1/routes_chat.py:201`
**Problem:** Every chat request does a full DB round-trip (open session → query → update `updated_at` → commit → close) after the LLM responds.
**Fix:** Batch this into the response flow or use a lightweight async DB update.

### 2.4 [HIGH] RAG retrieval is synchronous and blocks event loop
**File:** `ai_engine/services/ai_service.py:426-433`
**Problem:** `retrieve_context_docs()` calls `vector_store.similarity_search()` synchronously. This involves embedding the query (Ollama/FastEmbed CPU inference) + PostgreSQL vector distance query. Takes 100ms-2s.
**Fix:** Wrap in `asyncio.to_thread()`.

---

## 3. Backend — Database Queries

### 3.1 [MEDIUM] N+1 queries in `extract_facts_from_exchange()`
**File:** `ai_engine/services/fact_service.py:210-238`
**Problem:** For each extracted fact, a separate `db.query(UserFact).filter(...)` is executed (line 221). If LLM extracts 5 facts, that's 5 round trips inside a loop + the initial `_load_facts()` query.
**Fix:** Load all existing facts for the user in one query, then do in-memory lookups.

### 3.2 [MEDIUM] N+1 in `clear_stale_private_sessions()`
**File:** `ai_engine/services/session_service.py:79-100`
**Problem:** Loads all stale sessions, then creates a NEW `SQLChatMessageHistory` per session, plus separate `db.query(UserFact).filter(...)` delete per session.
**Fix:** Batch delete messages and facts in a single query per operation.

### 3.3 [HIGH] `get_cost_summary_full()` loads entire token_usage table into Python
**File:** `ai_engine/services/cost_tracker.py:177-236`
**Problem:** `db.query(TokenUsage).all()` loads every row into memory and aggregates in Python.
**Fix:** Use SQL `GROUP BY` and `SUM()` — let the database do the aggregation.

### 3.4 [MEDIUM] Missing indexes
**File:** `ai_engine/db/models.py`
**Problem:** Frequently-queried columns lack indexes:
- `SessionFactExclusion.fact_id` (line 57)
- `ConversationSummaryModel.last_message_id`
- `ChatSessionModel.is_private` + `ChatSessionModel.updated_at` (composite for stale cleanup query)
**Fix:** Add SQLAlchemy `index=True` to these columns.

---

## 4. Backend — Startup & Module Import

### 4.1 [HIGH] `_cleanup_stale_files()` makes N+1 storage existence checks
**File:** `main.py:26-69`
**Problem:** At startup, loads ALL `UploadedFileModel` records and calls `file_exists()` for each one. With R2, this is an HTTP HEAD request per file. 50 files = 50 network round trips blocking startup.
**Fix:** Run cleanup in a background thread; batch-check files if possible.

### 4.2 [HIGH] Global LLM + Agent created at module import time
**File:** `ai_engine/services/agentic_ai_service.py:27-28`
**Problem:** `_agentic_llm = get_chat_llm()` and `_agent_executor = create_legal_assistant_agent(_agentic_llm)` run at module level. `get_chat_llm()` → `_create_llm("chat")` → `_get_model_for_role("chat")` which opens a DB session to query `AppConfig`. This triggers DB connection during import.
**Fix:** Move to lazy initialization (create on first use, not at import).

### 4.3 [MEDIUM] `Base.metadata.create_all()` at import time
**File:** `main.py:23`
**Problem:** Runs `create_all(bind=engine)` at module level, blocking on DB connectivity every time the module is imported.
**Fix:** Move inside `lifespan()` or `create_app()`.

### 4.4 [MEDIUM] Verbose `print()` of full LLM context on every request
**File:** `ai_engine/services/ai_service.py:319-325`
**File:** `ai_engine/agent/core/main_agent.py:131-138`
**Problem:** Prints every message in the LLM context with role and content preview to stdout. Synchronous I/O blocking, significant in production.
**Fix:** Use proper logging (e.g., `logging.debug()`) and gate behind log level; make async if needed.

---

## 5. Backend — LLM & Background Tasks

### 5.1 [HIGH] No streaming — full response waits for complete generation
**File:** `ai_engine/services/ai_service.py:329-331`
**File:** `ai_engine/services/agentic_ai_service.py`
**Problem:** Both `process_chat` and `process_chat_agentic` use `llm.invoke()` / `agent_executor.ainvoke()` which wait for the complete response. Users see nothing for 3-10+ seconds.
**Fix:** Implement SSE streaming with `llm.astream()` — tokens appear incrementally for instant perceived speed.

### 5.2 [MEDIUM] Background `update_summary_from_exchange` makes 2 LLM calls sequentially
**File:** `ai_engine/services/legal_info_extractor.py:41-78`
**Problem:** Runs text summary LLM call, then fact extraction LLM call sequentially. These are independent.
**Fix:** Run summary extraction and fact extraction in parallel using `asyncio.gather()`.

### 5.3 [MEDIUM] No concurrency limiting for background tasks
**File:** `backend/api/v1/routes_chat.py:203-216`
**Problem:** Each chat request spawns 2 background tasks (summary + auto-title). No limit on concurrent background tasks.
**Fix:** Use a semaphore or queue to limit concurrent background LLM calls.

---

## 6. Backend — Rate Limiter

### 6.1 [MEDIUM] O(n) list filter on every request, unbounded memory
**File:** `backend/services/rate_limiter.py:22-26`
**Problem:** `check()` filters entire bucket list on every request: `[t for t in self._buckets[key] if t > cutoff]`. `defaultdict(list)` grows unbounded — never cleaned up.
**Fix:** Use a `collections.deque` with fixed maxlen, or a time-based LRU cache like `cachetools.TTLCache`.

---

## 7. Frontend

### 7.1 [HIGH] ChatMessage not memoized — all re-render on any state change
**File:** `frontend/src/components/chat/ChatMessage.tsx`
**Problem:** Rendered for every message in the list (line 497 of Chat.tsx) but not wrapped in `React.memo`. Any state change in parent `Chat` component triggers re-render of ALL message components.
**Fix:** Wrap `ChatMessage` in `React.memo` with proper comparison.

### 7.2 [HIGH] Facts + exclusions fetched on every session change (even when panel closed)
**File:** `frontend/src/pages/Chat.tsx:75-79`
**Problem:** `listFacts()` and `getSessionExclusions(sessionId)` called on every `sessionId` change regardless of whether facts panel is open.
**Fix:** Defer fetch until facts panel is opened; cache results.

### 7.3 [MEDIUM] PDF.js worker (~2-3MB) loaded at module level
**File:** `frontend/src/pages/Chat.tsx:16-19`
**Problem:** `pdfjs.GlobalWorkerOptions.workerSrc` set at module level — PDF.js and its worker load even for users who never view a PDF.
**Fix:** Dynamic import — load PDF.js only when a file is selected for preview.

### 7.4 [MEDIUM] Re-fetching all messages on every session change
**File:** `frontend/src/pages/Chat.tsx:156-180`
**Problem:** `useEffect` fetches entire chat history every time `sessionId` changes. No caching or incremental loading.
**Fix:** Cache fetched sessions; implement pagination/incremental loading for long conversations.

### 7.5 [LOW] 300s Axios timeout with no abort on unmount
**File:** `frontend/src/api/client.ts:7`
**Problem:** `timeout: 300000` means hung requests block UI for 5 minutes. No `AbortController` tied to component lifecycle.
**Fix:** Use `useEffect` cleanup to abort in-flight requests on component unmount.

---

## 8. Architecture

### 8.1 [MEDIUM] Each service function opens/closes its own DB session
**Files:** `fact_service.py`, `session_service.py`, `cost_tracker.py`, `summarization_service.py`
**Problem:** A single chat request triggers multiple services each opening `SessionLocal()` → close cycles. `update_summary_from_exchange` calls `get_or_create_summary()`, `update_summary()`, and `extract_facts_from_exchange()` — each with its own session.
**Fix:** Pass a single DB session through the request lifecycle via FastAPI dependency injection (`Depends(get_db)`) or a context manager.

### 8.2 [MEDIUM] `resolve_session_summary` called synchronously in agentic flow too
**File:** `ai_engine/services/agentic_ai_service.py:58`
**Problem:** Same issue as legacy flow — 2 DB queries + potentially 1 LLM call before the agent starts.
**Fix:** Async wrapper via `asyncio.to_thread()`.

---

## Quick Wins (fastest to implement, biggest impact)

| # | Change | Impact | Effort |
|---|--------|--------|--------|
| 1 | **Consolidate DB sessions per request** — pass `db: Session` to all service functions instead of each opening `SessionLocal()` | Cuts DB round-trips by 70-80% | Medium |
| 2 | Make all LLM calls async via `asyncio.to_thread()` | Event loop freed | Low |
| 3 | `React.memo` on `ChatMessage` | UI jank eliminated | Low |
| 4 | Lazy-load facts/exclusions in frontend | Wasted API calls gone | Low |
| 5 | Remove duplicate `get_session()` call | 1 DB query saved/request | Low |
| 6 | Gate `print()` debug output behind log level | I/O blocking removed | Low |
| 7 | Add streaming (SSE) | Instant perceived speed | Medium |
| 8 | Cache per-session summary until facts change | 1 LLM call saved/request | Medium |
