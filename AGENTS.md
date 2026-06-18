# AI-Project Agent Guidelines

## Setup
1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. Copy `.env.example` → `.env`, fill `GROQ_API_KEY`, `SECRET_KEY`, and `JINA_API_KEY`
4. For production: fill `NEON_DATABASE_URL`; for local dev it defaults to `sqlite:///./dev.db`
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
| AI Logic | `ai_engine/` | chat_sessions, conversation_summaries, message_store, user_facts, session_fact_exclusions, document_embeddings, prompt_versions | Chat, RAG, facts, embeddings, prompt version history |

All models inherit `Base` from `backend/db/engine.py` — there is no separate `ai_engine/db/sqlite.py` or `ai_engine/db/engine.py`.

Key quirks:
- Cross-layer imports: `backend/` imports `ai_engine/` directly; `ai_engine/` also imports `backend.db.engine` for shared DB session
- LLMs created via `ai_engine/services/llm_factory.py` — lazy-cached per role (`chat`, `extractor`), configurable at runtime via `AppConfig` table
- Background tasks (summary extraction + auto-title) run post-response via `BackgroundTasks`
- Token usage tracked via `cost_tracker.py` and written to `TokenUsage` table

## Entrypoint
`main.py:create_app()` builds FastAPI, mounts 6 routers: health, user, chat, admin, files, facts. `CORS_ORIGIN` env var controls allowed origin (defaults to `*`).

## Site-Hosting
When `frontend/dist/` exists, the app serves the built frontend on `/{path}` and mounts `assets/` as static files. API routes and `/docs` take precedence. Without a built frontend, the root returns a JSON welcome message.

## Key Files (non-obvious ones)

### backend/
- `core/auth.py` — JWT (HS256, 30min access / 7-day refresh), bcrypt, reads Bearer header first then cookie fallback
- `services/embedding_service.py` — Background file embedding via Jina API, delegates to `ai_engine/services/rag_service.py` (inline thread, no subprocess)
- `services/file_storage.py` — Cloudflare R2 storage with local filesystem fallback; auto-detects R2 via env vars
- `services/rate_limiter.py` — In-memory sliding window: 20 req/hr per user, 50 req/5min global
- `db/engine.py` — Shared SQLAlchemy engine for both layers (`NEON_DATABASE_URL` or `sqlite:///./dev.db`)

### ai_engine/
- `services/llm_factory.py` — LLM factory with role-based caching, hot-reload via `reload_llm(role)`
- `services/prompt_service.py` — Configurable prompt management with version history (12 prompt keys, Admin UI)
- `services/cost_tracker.py` — Token cost tracking using `tokencost` library, writes to `TokenUsage` table
- `services/fact_service.py` — User fact CRUD + per-session exclusion logic
- `services/chat_history_service.py` — LangChain `SQLChatMessageHistory` wrapper with dedup
- `services/langfuse_service.py` — Tracing via Langfuse 4.x API
- `db/vector_store.py` — PGVectorStore for embeddings via Jina API (no-op fallback for SQLite mode)
- `db/models.py` — All AI-layer models: `ChatSessionModel`, `ConversationSummaryModel`, `UserFact`, `SessionFactExclusion`, `TokenUsage`, `AppConfig`, `PromptVersion`
- `prompts/prompt_builder.py` — Assembles system messages from configurable prompt sections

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
| POST | `/` | JWT | Chat |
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
| GET | `/prompts` | List configurable prompts |
| PUT | `/prompts` | Update a prompt (saves old version) |
| GET | `/prompts/{key}/versions` | Version history for a prompt |
| POST | `/prompts/{key}/restore/{id}` | Restore a previous version |
| DELETE | `/prompts/{key}` | Reset prompt to default |

### Other
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Health check |
| GET | `/api/v1/files/{id}` | Download file by ID |

## Chat Flows

### `POST /api/v1/chat/`
1. RAG: `retrieve_context_docs` (via PGVectorStore, 3 docs via Jina embeddings)
2. Compose system prompt from 7 configurable sections (role, objective, priority, rules, mode, tone, language)
3. LLM → post-process `[NEEDS_INFO]` / `[USED_RAG_CONTEXT]` tokens

## Behavioral Rules
- **Needs info**: Chat emits `[NEEDS_INFO]` + JSON. Follow-up mode strips `[NEEDS_INFO]`
- **Citations**: LLM outputs `[USED_RAG_CONTEXT]` iff RAG was used. Post-processing: token present → keep citations; absent → clear
- **File upload**: Prepended as `[Uploaded File Content]` before user message
- **Background extractor**: `update_summary_from_exchange` runs post-response, newer facts override older
- **Rate limiting**: 20 requests/hour per user, 50 requests/5 minutes global (in-memory, resets on restart)
- **File storage**: R2 in production (all 4 `R2_*` env vars required), local `uploads/` directory in dev
- **Prompt configuration**: All prompts configurable via Admin Dashboard → Prompts tab, with version history

## Env Vars
| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `GROQ_API_KEY` | Yes | — | LLM provider |
| `SECRET_KEY` | Yes | — | JWT signing |
| `NEON_DATABASE_URL` | No* | `sqlite:///./dev.db` | PostgreSQL DB (*required for production; SQLite is dev-only, PGVector/embeddings are no-op) |
| `JINA_API_KEY` | Yes | — | Jina Embeddings API (get free at https://jina.ai/embeddings) |

| `R2_ACCOUNT_ID` | No | — | Cloudflare R2 (file storage) |
| `R2_ACCESS_KEY_ID` | No | — | Cloudflare R2 |
| `R2_SECRET_ACCESS_KEY` | No | — | Cloudflare R2 |
| `R2_BUCKET_NAME` | No | — | Cloudflare R2 |
| `CORS_ORIGIN` | No | `*` | CORS allowed origin |
| `LANGFUSE_*` | No | — | Optional tracing |

## Important Constraints
- **SQLite dev mode is limited**: PGVector embedding operations are no-ops when using SQLite (vector search returns empty). Full functionality requires `NEON_DATABASE_URL`.
- **Periodic cleanup**: A background task clears private sessions inactive for >1 hour (runs every 5 minutes).
- **Schema migration in main.py**: `ALTER TABLE uploaded_files ADD COLUMN chunks_count INTEGER` runs at import time with silent catch for "column already exists". Not a proper migration system.

## Language Preference

Always respond to the user in Arabic. Keep programming terms, tool names, file paths, and code snippets in English. Use Unicode BiDi marks for RTL formatting as described below.

## RTL Text Formatting

When writing Arabic responses with mixed English text, always use Unicode BiDi Embedding marks:
- Start each Arabic paragraph with \u202B (RLE ‫)
- Wrap every English word/phrase with \u202A (LRE ‪) before and \u202C (PDF ‬) after
- End each Arabic paragraph with \u202C (PDF ‬)

This ensures correct text ordering in terminals without native RTL support.