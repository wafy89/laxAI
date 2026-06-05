# AI-Project Agent Guidelines

## Setup
1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. Copy `.env.example` → `.env`, fill `GROQ_API_KEY` and `SECRET_KEY`
4. Ollama must be running locally with `bge-m3` model pulled for vector embeddings
5. For production: fill `NEON_DATABASE_URL`; for local dev it defaults to `sqlite:///./dev.db`
6. Database tables auto-create on import via `Base.metadata.create_all(bind=engine)` in `main.py` (runs at module level, not inside `create_app()`)

## Running
- Backend: `uvicorn main:app --reload` (http://localhost:8000/docs)
- Frontend: `cd frontend && npm run dev` (Vite, `/api/*` and `/uploads/*` proxied to :8000)

## Verification Commands
- No test suite exists. No CI workflows. Verify manually by starting both servers.
- Frontend typecheck: `cd frontend && npx tsc -b`
- Frontend lint: `cd frontend && npm run lint`
- Frontend build: `cd frontend && npm run build` (runs `tsc -b && vite build`)

## Architecture — Single PostgreSQL, Two Logical Layers

Both `backend/` and `ai_engine/` share one database via `backend/db/engine.py` (`NEON_DATABASE_URL`, defaults to `sqlite:///./dev.db` for local dev).

| Layer | Dir | Tables | Contents |
|-------|-----|--------|----------|
| API/Auth | `backend/` | users, uploaded_files, app_config, token_usage | Auth, file upload, cost tracking |
| AI Logic | `ai_engine/` | chat_sessions, conversation_summaries, message_store, user_facts, session_fact_exclusions, document_embeddings | Chat, RAG, facts, embeddings |

All models inherit `Base` from `backend/db/engine.py` — there is no separate `ai_engine/db/sqlite.py` or `ai_engine/db/engine.py`.

Key quirks:
- Cross-layer imports: `backend/` imports `ai_engine/` directly; `ai_engine/` also imports `backend.db.engine` for shared DB session
- LLMs created via `ai_engine/services/llm_factory.py` — lazy-cached per role (`chat`, `extractor`), configurable at runtime via `AppConfig` table
- Background tasks (summary extraction + auto-title) run post-response via `BackgroundTasks`
- Agentic file context stored in `_session_files` dict (in-memory, lost on restart)
- `TokenUsageCallback` in `cost_tracker.py` tracks LLM token costs per call

## Entrypoint
`main.py:create_app()` builds FastAPI, mounts 6 routers: health, user, chat, admin, files, facts. `CORS_ORIGIN` env var controls allowed origin (defaults to `*`).

## Site-Hosting
When `frontend/dist/` exists, the app serves the built frontend on `/{path}` and mounts `assets/` as static files. API routes and `/docs` take precedence. Without a built frontend, the root returns a JSON welcome message.

## Key Files (non-obvious ones)

### backend/
- `core/auth.py` — JWT (HS256, 30min access / 7-day refresh), bcrypt, reads Bearer header first then cookie fallback
- `services/embedding_service.py` — Background PGVector embedding (with timeout), delegates to `ai_engine/services/rag_service.py`
- `services/file_storage.py` — Cloudflare R2 storage with local filesystem fallback; auto-detects R2 via env vars
- `services/rate_limiter.py` — In-memory sliding window: 20 req/hr per user, 50 req/5min global
- `db/engine.py` — Shared SQLAlchemy engine for both layers (`NEON_DATABASE_URL` or `sqlite:///./dev.db`)

### ai_engine/
- `agent/core/main_agent.py` — Agent executor + `run_legal_assistant_agent`
- `agent/tools/` — `search_german_legal_documents`, `ask_for_clarifying_information`, file content tools
- `services/llm_factory.py` — LLM factory with role-based caching, hot-reload via `reload_llm(role)`
- `services/cost_tracker.py` — Token cost tracking using `tokencost` library, writes to `TokenUsage` table
- `services/fact_service.py` — User fact CRUD + per-session exclusion logic
- `services/chat_history_service.py` — LangChain `SQLChatMessageHistory` wrapper with dedup
- `services/langfuse_service.py` — Tracing via Langfuse 4.x API
- `db/vector_store.py` — PGVectorStore for embeddings (no-op fallback for SQLite mode). Replaces old FAISS index
- `db/models.py` — All AI-layer models: `ChatSessionModel`, `ConversationSummaryModel`, `UserFact`, `SessionFactExclusion`, `TokenUsage`, `AppConfig`
- `prompts/agent_prompts/agent_system_prompt.py` — Static agent system prompt (edit here for agent behavior)

### frontend/
- React 19 + Vite 8 + Tailwind CSS 4 + react-router-dom 7 + TypeScript 6
- Axios client with interceptors, proxy via `vite.config.ts` (`/api` + `/uploads` → :8000)
- Dark theme (`<html class="dark">`)
- react-pdf for PDF rendering

## Endpoints

### Auth (prefix `/api/v1/auth`)
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/register` | — | Register |
| POST | `/login` | — | Login → JWT cookie |
| POST | `/logout` | — | Clear JWT cookie |
| GET | `/me` | JWT | Current user |
| POST | `/refresh` | JWT | Refresh token |

### Chat (prefix `/api/v1/chat`)
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/` | JWT | Legacy chat |
| POST | `/agentic` | JWT | Agent-based chat |
| GET | `/history` | JWT | Chat history |
| GET | `/sessions` | JWT | List sessions |
| POST | `/sessions` | JWT | Create session |
| PUT | `/sessions/{id}` | JWT | Update session |
| DELETE | `/sessions/{id}` | JWT | Delete session |
| DELETE | `/sessions/{id}/messages` | JWT | Clear session messages |
| PUT | `/sessions/{id}/privacy` | JWT | Toggle private session |
| GET | `/health` | — | AI configured check |
| GET | `/facts` | JWT | List user facts |
| PUT | `/facts` | JWT | Create/update fact by label |
| PUT | `/facts/{id}` | JWT | Edit fact by ID |
| DELETE | `/facts/{id}` | JWT | Delete fact permanently |
| GET | `/sessions/{id}/exclusions` | JWT | List excluded facts in session |
| PUT | `/sessions/{id}/exclusions` | JWT | Replace session exclusions |
| GET | `/sessions/{id}/session-facts` | JWT | List facts extracted in session |
| DELETE | `/sessions/{id}/session-facts` | JWT | Delete session's extracted facts |
| GET | `/sessions/{id}/resolved-summary` | JWT | Preview summary after exclusions |

### Admin (prefix `/api/v1/admin`, admin role required)
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/upload` | Upload + embed file |
| GET | `/files` | List uploaded files |
| DELETE | `/files/{id}` | Delete file + embeddings |
| POST | `/files/{id}/reembed` | Re-embed a file |
| GET | `/vector-store-info` | Debug vector store stats |
| POST | `/backfill-facts` | Backfill facts from summaries |
| GET | `/cost-summary` | Token cost summary (supports `?start=` and `?end=`) |
| GET | `/models` | Get active LLM models |
| PUT | `/models` | Set active LLM models |

### Other
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Health check |
| GET | `/api/v1/files/{id}` | Download file by ID |

## Chat Flows

### Legacy (`POST /api/v1/chat/`)
1. Intake gate (`precheck_needed_info_intake`) — skipped if file uploaded
2. RAG: `retrieve_context_docs` (via PGVectorStore, 3 docs via bge-m3)
3. LLM → post-process `[NEEDS_INFO]` / `[USED_RAG_CONTEXT]` tokens

### Agentic (`POST /api/v1/chat/agentic`)
1. Tools: `search_german_legal_documents`, `ask_for_clarifying_information`
2. File content injected as SystemMessage (only on fresh uploads via `is_fresh_upload` flag, not from history)
3. Needs-info detection priority: tool call → `[NEEDS_INFO]` token → JSON object → normalizer fallback
4. `ask_for_clarifying_information` short-circuits when file is present

## Behavioral Rules
- **Needs info**: Legacy emits `[NEEDS_INFO]` + JSON; agentic calls clarification tool. Follow-up mode bypasses intake gate, strips `[NEEDS_INFO]`
- **Citations**: LLM outputs `[USED_RAG_CONTEXT]` iff RAG was used. Post-processing: token present → keep citations; absent → clear. `rag_used` determined by token, NOT tool invocation
- **File upload**: Intake gate skipped. Legacy: prepended as `[Uploaded File Content]`. Agentic: injected as SystemMessage with priority instruction (only on fresh upload, not from history)
- **Current question priority**: All prompts start with "Your primary focus is the user's most recent question..."
- **Background extractor**: `update_summary_from_exchange` runs post-response, newer facts override older
- **Rate limiting**: 20 requests/hour per user, 50 requests/5 minutes global (in-memory, resets on restart)
- **File storage**: R2 in production (all 4 `R2_*` env vars required), local `uploads/` directory in dev

## Env Vars
| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `GROQ_API_KEY` | Yes | — | LLM provider |
| `SECRET_KEY` | Yes | — | JWT signing |
| `NEON_DATABASE_URL` | No* | `sqlite:///./dev.db` | PostgreSQL DB (*required for production; SQLite is dev-only, PGVector/embeddings are no-op) |
| `OLLAMA_BASE_URL` | No | `http://localhost:11434` | Local embeddings |
| `R2_ACCOUNT_ID` | No | — | Cloudflare R2 (file storage) |
| `R2_ACCESS_KEY_ID` | No | — | Cloudflare R2 |
| `R2_SECRET_ACCESS_KEY` | No | — | Cloudflare R2 |
| `R2_BUCKET_NAME` | No | — | Cloudflare R2 |
| `CORS_ORIGIN` | No | `*` | CORS allowed origin |
| `LANGFUSE_*` | No | — | Optional tracing |

## Important Constraints
- **SQLite dev mode is limited**: PGVector embedding operations are no-ops when using SQLite (vector search returns empty). Full functionality requires `NEON_DATABASE_URL`.
- **Agentic file state in-memory**: `_session_files` dict is lost on server restart — file context for in-progress agentic sessions will not survive a restart.
- **Periodic cleanup**: A background task clears private sessions inactive for >1 hour (runs every 5 minutes).
- **Schema migration in main.py**: `ALTER TABLE uploaded_files ADD COLUMN chunks_count INTEGER` runs at import time with silent catch for "column already exists". Not a proper migration system.

## TODOs
- **TODO: Fix total chunks when changing embedding models.** Currently hardcoded for bge-m3 (1024-dim). If switching to a different embedding model, recalculate `vector_size` in `PGVectorStore` creation (`ai_engine/db/vector_store.py:88`). The `backend/services/embedding_service.py` FAISS rebuild logic also needs the dimension updated (though FAISS is no longer used, the embedding service may still reference it).