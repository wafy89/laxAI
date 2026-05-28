# AI-Project Agent Guidelines

## Setup
1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. Copy `.env.example` → `.env`, fill `OPENAI_API_KEY` and `SECRET_KEY`
4. DBs (`api.db`, `ai.db`) auto-create on first run

## Running
- Dev: `uvicorn main:app --reload`
- Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

## Architecture
Two-layer split with separate SQLite databases:

| Layer | Dir | DB | Contents |
|-------|-----|----|----------|
| API/Auth | `backend/` | `api.db` | users, uploaded_files |
| AI Logic | `ai_engine/` | `ai.db` | chat_history (LangChain), chat_sessions, conversation_summaries |

Entry point: `main.py` creates the FastAPI app, mounts routers, creates tables on startup.

## Key Files

### backend/
- `api/v1/routes_chat.py` — Chat endpoints (legacy + agentic)
- `api/v1/routes_user.py` — Register, login, logout, token refresh
- `api/v1/routes_admin.py` — File upload/delete/reembed, vector store info
- `api/v1/routes_files.py` — File download by ID
- `core/auth.py` — JWT (HS256, 30min expiry), bcrypt passwords, role-based deps
- `db/api/sqlite.py` — API database engine (pool_size=5 default, timeout=60)
- `db/api/models.py` — UserModel, UploadedFileModel
- `schemas/` — Pydantic models: user, chat, ai

### ai_engine/
- `services/ai_service.py` — Legacy chat orchestration (intake gate, RAG, [NEEDS_INFO], citations)
- `services/agentic_ai_service.py` — Agentic chat orchestration (LangChain agent wrapper)
- `services/chat_history_service.py` — LangChain SQLChatMessageHistory wrapper, dedup, citations
- `services/session_service.py` — Chat session CRUD (with auto-title)
- `services/summarization_service.py` — Conversation summary CRUD
- `services/legal_info_extractor.py` — Background legal-fact extraction from exchanges
- `services/rag_service.py` — PDF/txt document processing, German law splitting, FAISS embedding
- `services/file_context_service.py` — Chat file upload validation and text extraction
- `services/langfuse_service.py` — Langfuse tracing helpers (4.x API)
- `agent/core/main_agent.py` — Agent executor creation + `run_legal_assistant_agent`
- `agent/tools/rag_tools.py` — `search_german_legal_documents` tool
- `agent/tools/file_tools.py` — `get_uploaded_file_content_tool` (in-memory session store)
- `agent/tools/clarification_tools.py` — `ask_for_clarifying_information` tool
- `prompts/prompt_builder.py` — Legacy flow prompt assembly (system, RAG, summary, history, intake, normalize)
- `prompts/agent_prompts/agent_system_prompt.py` — Static agent system prompt
- `db/sqlite.py` — AI database engine + `@retry_on_lock` decorator
- `db/vector_store.py` — FAISS vector store factory (bge-m3 via Ollama)

## API Endpoints
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | / | — | Welcome |
| GET | /docs | — | Swagger UI |
| GET | /health | — | Health check |
| POST | /api/v1/auth/register | — | Register user |
| POST | /api/v1/auth/login | — | Login → JWT cookie |
| POST | /api/v1/auth/logout | — | Clear JWT cookie |
| POST | /api/v1/chat/ | JWT | Legacy chat (process_chat) |
| POST | /api/v1/chat/agentic | JWT | Agent-based chat |
| GET | /api/v1/chat/history | JWT | User's chat history |
| GET | /api/v1/chat/health | — | AI configured? |
| POST | /api/v1/admin/upload | Admin | Upload → embed in FAISS |
| GET | /api/v1/admin/vector-store-info | Admin | Debug vector store |

## Chat Flows

### Legacy (`process_chat`)
1. Intake gate: `precheck_needed_info_intake` (skipped if file uploaded)
2. RAG retrieval: `retrieve_context_docs` (3 docs via bge-m3 embeddings)
3. Prompt assembly: system + summary + RAG + history + user
4. LLM invoke → post-processing:
   - `[NEEDS_INFO]` prefix → extract questions, return `needs_more_info: true`
   - `[USED_RAG_CONTEXT]` token → keep citations
   - `normalize_response_contract` fallback for inline questions

### Agentic (`process_chat_agentic`)
1. Tools: `search_german_legal_documents`, `get_uploaded_file_content_tool`, `ask_for_clarifying_information`
2. File content injected as SystemMessage with priority instruction
3. Post-processing: check `intermediate_steps`, JSON prefix, normalizer fallback
4. Citations only when LLM outputs `[USED_RAG_CONTEXT]`

## Behavioral Rules

### Needs Info
- Legacy: LLM outputs `[NEEDS_INFO]` + JSON array of questions
- Agentic: agent calls `ask_for_clarifying_information` tool
- API response: `{"answer": "...", "needs_more_info": true, "needed_info": [...]}`
- Follow-up mode: intake gate bypassed, LLM instructed to answer (not ask), `[NEEDS_INFO]` stripped if present

### File Upload
- Intake gate skipped (file provides context)
- File content injected as SystemMessage / prepended to user message
- Agentic: file persists in `_session_files[user_id]` across follow-ups
- Agentic: tool short-circuits `ask_for_clarifying_information` if file present

### Citations
- LLM outputs `[USED_RAG_CONTEXT]` at end of answer iff RAG content was used
- Post-processing: token present → citations kept; absent → citations cleared
- `rag_used` determined by token, NOT by tool invocation

### Background Extractor
- `update_summary_from_exchange` runs as `BackgroundTasks` (post-response)
- Extracts legal facts, merges into `conversation_summaries`, newer overrides older

### Current Question Priority
- All prompts start with: "Your primary focus is the user's most recent question..."
- Prevents historical context from distracting the LLM

## Env Vars
| Variable | Required | Default |
|----------|----------|---------|
| `OPENAI_API_KEY` | Yes | — |
| `SECRET_KEY` | Yes | — |
| `API_DATABASE_URL` | No | `sqlite:///./api.db` |
| `AI_DATABASE_URL` | No | `sqlite:///./ai.db` |
| `OLLAMA_BASE_URL` | No | `http://localhost:11434` |

## Notes
- `langchain_classic` import in `main_agent.py` → use `langchain` instead
- Ollama must be running locally with `bge-m3` model pulled for FAISS retrieval
- FAISS index at `faiss_index/`; uploads at `uploads/`
- `app.db` is unused legacy
