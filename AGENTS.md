# AI-Project Agent Guidelines

## Setup
1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. Copy `.env.example` → `.env`, fill `GROQ_API_KEY` and `SECRET_KEY`
4. Ollama must be running locally with `bge-m3` model pulled for FAISS
5. DBs (`api.db`, `ai.db`) auto-create on first `uvicorn` start (table creation runs at import time in `main.py`, not inside `create_app()`)

## Running
- Backend: `uvicorn main:app --reload` (http://localhost:8000/docs)
- Frontend: `cd frontend && npm run dev` (Vite, `/api/*` proxied to :8000)

## Architecture Two-Layer Split

| Layer | Dir | DB | Contents |
|-------|-----|----|----------|
| API/Auth | `backend/` | `api.db` | users, uploaded_files |
| AI Logic | `ai_engine/` | `ai.db` | chat_sessions, conversation_summaries (LangChain `message_store` table auto-created by SQLChatMessageHistory) |

Key quirks:
- Cross-layer imports: `backend/` imports `ai_engine/` directly (no dependency inversion layer)
- LLMs (`ChatGroq`) instantiated at module level in `ai_service.py` and `agentic_ai_service.py` — singletons
- Background tasks (summary extraction + auto-title) run post-response via `BackgroundTasks`; AI DB uses `@retry_on_lock` for SQLite write contention
- Agentic file context stored in `_session_files` dict (in-memory, lost on restart)

## Entrypoint
`main.py:create_app()` builds FastAPI, mounts 5 routers: health, auth, chat, admin, files. CORS open (`*`).

## Key Files (non-obvious ones)

### backend/
- `core/auth.py` — JWT (HS256, 30min access / 7-day refresh), bcrypt, reads Bearer header first then cookie fallback
- `services/embedding_service.py` — Cross-layer bridge for FAISS embedding/deletion
- `db/api/sqlite.py` — WAL mode, `pool_size=5`, `timeout=60`

### ai_engine/
- `db/sqlite.py` — WAL mode + `@retry_on_lock` decorator (3 retries, exponential backoff)
- `agent/core/main_agent.py` — Agent executor + `run_legal_assistant_agent`
- `chat_history_service.py` — LangChain `SQLChatMessageHistory` wrapper with dedup
- `prompts/agent_prompts/agent_system_prompt.py` — static agent system prompt (edit here for agent behavior)
- `langfuse_service.py` — tracing via Langfuse 4.x API

### frontend/
- React 19 + Vite 8 + Tailwind CSS 4 + react-router-dom 7
- Axios client with interceptors, proxy via `vite.config.ts`
- Dark theme (`<html class="dark">`)

## Endpoints
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/auth/register` | — | Register |
| POST | `/api/v1/auth/login` | — | Login → JWT cookie |
| POST | `/api/v1/auth/logout` | — | Clear JWT cookie |
| POST | `/api/v1/chat/` | JWT | Legacy chat |
| POST | `/api/v1/chat/agentic` | JWT | Agent-based chat |
| GET | `/api/v1/chat/history` | JWT | Chat history |
| GET | `/api/v1/chat/facts` | JWT | List user facts |
| PUT | `/api/v1/chat/facts` | JWT | Create/update fact by label |
| PUT | `/api/v1/chat/facts/{id}` | JWT | Edit fact by ID |
| DELETE | `/api/v1/chat/facts/{id}` | JWT | Delete fact permanently |
| GET | `/api/v1/chat/sessions/{id}/exclusions` | JWT | List excluded facts in session |
| PUT | `/api/v1/chat/sessions/{id}/exclusions` | JWT | Replace session exclusions |
| GET | `/api/v1/chat/sessions/{id}/resolved-summary` | JWT | Preview summary after exclusions |
| POST | `/api/v1/admin/upload` | Admin | Upload + embed in FAISS |
| POST | `/api/v1/admin/backfill-facts` | Admin | Backfill facts from text summaries |
| GET | `/api/v1/admin/vector-store-info` | Admin | Debug vector store |

## Chat Flows

### Legacy (`POST /api/v1/chat/`)
1. Intake gate (`precheck_needed_info_intake`) — skipped if file uploaded
2. RAG: `retrieve_context_docs` (3 docs via bge-m3)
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

## Env Vars
| Variable | Required | Default |
|----------|----------|---------|
| `GROQ_API_KEY` | Yes | — |
| `SECRET_KEY` | Yes | — |
| `OLLAMA_BASE_URL` | No | `http://localhost:11434` |
| `API_DATABASE_URL` | No | `sqlite:///./api.db` |
| `AI_DATABASE_URL` | No | `sqlite:///./ai.db` |
| `LANGFUSE_*` | No | optional tracing |

## Notes
- `langchain_classic` import in `main_agent.py` → use `langchain` instead
- FAISS index at `faiss_index/`; uploads at `uploads/` (both gitignored)
- Error mapping in chat router: Groq API errors → HTTP 503/429/500/502

## TODOs

- **TODO: Fix total chunks when changing embedding models.** Currently hardcoded for bge-m3 (1024-dim). If switching to a different embedding model, recalculate `vector_size` in `PGVectorStore` creation and update the per-chunk storage math in `docs/cloud-migration-plan.md`. The `backend/services/embedding_service.py:96-104` FAISS rebuild logic also needs the dimension updated.
- **TODO: Add token cost tracking for cloud embedding API** if ever switched from local Ollama. Cloud APIs return token counts in their response — add `record_usage()` call in the embedding pipeline.
