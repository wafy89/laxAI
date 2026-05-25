# AI-Project Agent Guidelines

## Setup
1. Create virtual env: `python -m venv .venv && source .venv/bin/activate`
2. Install deps: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill OPENAI_API_KEY, SECRET_KEY
4. DBs auto-create on first run: api.db (users/auth) and ai.db (chat history)

## Running
- Dev server: `uvicorn main:app --reload`
- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Architecture
- Split layers: 
  - `backend/` = API/auth layer (uses api.db)
  - `ai_engine/` = AI logic layer (uses ai.db)
- Two separate SQLite databases:
  - API database: sqlite:///./api.db (users, auth, uploaded files)
  - AI database: sqlite:///./ai.db (chat history, summaries, RAG data)
- Database engines use `pool_size=1, max_overflow=0, timeout=60` (see PROJECT.md lines 132, 141)
- Entry point: `main.py` creates FastAPI app

## Key Conventions
- Env vars: OPENAI_API_KEY (required), SECRET_KEY (required), OLLAMA_BASE_URL (optional, defaults to http://localhost:11434)
- Database URLs:
  - API_DATABASE_URL (defaults to sqlite:///./api.db)
  - AI_DATABASE_URL (defaults to sqlite:///./ai.db)
- API routes: 
  - Auth: `/api/v1/auth/*` (backend/routes_*)
  - Chat: `/api/v1/chat/*` (backend/routes_chat)
  - Admin: `/api/v1/admin/*` (backend/routes_admin)
- DB init: Tables created automatically via SQLAlchemy metadata (main.py)
- No migrations needed for SQLite (schemas in db/models.py)

## Database Schemas
### api.db (backend/db/api/)
- users table: id, email, hashed_password, full_name, is_active, role
- uploaded_files table: id, filename, original_filename, file_path, size_bytes, content_type, uploaded_by, uploaded_at

### ai.db (ai_engine/db/)
- conversation_summaries table: id, user_id, summary, last_message_id, updated_at
- chat_sessions table: id, user_id, title, created_at, updated_at
- chat_history table: managed by LangChain's SQLChatMessageHistory (id, session_id, message JSON)

## Project Structure
- `backend/` contains:
  - api/v1/ - route handlers (chat, admin, auth)
  - core/ - auth, security, config
  - db/ - database connections and models
  - schemas/ - Pydantic models
  - services/ - business logic
- `ai_engine/` contains:
  - services/ - AI services (chat, history, summarization, etc.)
  - db/ - AI database connections and models
  - history/ - chat history implementations
  - prompts/ - prompt templates
  - tools/ - agent tools
  - models/ - LLM configurations
  - chains/ - LangChain chains

## API Endpoints (from PROJECT.md)
- GET / - Welcome message
- GET /docs - Swagger UI
- GET /health/ - Health check
- POST /api/v1/auth/register - Register user
- POST /api/v1/auth/login - Login (returns JWT cookie)
- POST /api/v1/auth/logout - Clear JWT cookie
- POST /api/v1/chat/ - JWT - Legacy chat (process_chat)
- POST /api/v1/chat/agentic - JWT - Agent-based chat (process_chat_agentic)
- GET /api/v1/chat/history - JWT - Get user's chat history
- GET /api/v1/chat/health - Check if AI is configured
- POST /api/v1/admin/admin/upload - Admin - Upload file → embed in FAISS
- GET /api/v1/admin/admin/vector-store-info - Admin - Debug: show vector store contents

## Authentication
- JWT-based with HS256, stored in HTTP-only cookie and/or Authorization header
- 30-minute token expiry
- Two roles: `user` (default) and `admin` (for file uploads, vector store inspection)
- Passwords hashed with bcrypt
- Auth code: backend/core/auth.py

## Important Notes
- Legacy vs Agentic chat: Two different chat flows exist
  - Legacy: process_chat (ai_service.py)
  - Agentic: process_chat_agentic (agentic_ai_service.py) with tool use
- File uploads go to /uploads/ directory
- FAISS vector store persists to /faiss_index/ directory
- app.db file is unused legacy (can be ignored)

## Feature Rules & Behavioral Guidelines

### Langfuse Tracing (Langfuse 4.x)
- Use `client.start_observation()` which returns a `LangfuseSpan` with `.update()` and `.end()` methods
- Do NOT use `client.start_as_current_observation()` — it returns an `_AgnosticContextManager` without `.update()`
- Replace `__enter__()` / `__exit__()` pattern with direct `.end()` calls
- Files: `ai_engine/services/langfuse_service.py`, `ai_engine/services/ai_service.py`, `ai_engine/services/agentic_ai_service.py`

### [NEEDS_INFO] Structured Response
- When the LLM needs more information, it MUST output ONLY `[NEEDS_INFO]` followed by a JSON list of questions
- NEVER give a partial answer AND ask questions inline — either answer fully or use `[NEEDS_INFO]`
- The API response format: `{"answer": "The system needs more information to provide an accurate response.", "needs_more_info": true, "needed_info": [...]}`
- Three detection layers (legacy flow):
  1. Pre-answer intake gate (`precheck_needed_info_intake`) — runs before LLM
  2. `[NEEDS_INFO]` prefix parsing — catches LLM-compliant responses
  3. `normalize_response_contract` fallback — detects inline questions and restructures them
- Agentic flow: agent should call `ask_for_clarifying_information` tool; post-processing checks `intermediate_steps`, JSON prefix, and normalizer fallback

### Follow-up After [NEEDS_INFO] — No Clarification Loop
- When the previous AI message was `[NEEDS_INFO]`, `followup_to_needed_info` is `True`
- In follow-up mode:
  - Intake gate returns `needs_more_info: false` immediately
  - System prompt uses `FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION` — LLM must answer, not ask
  - Agent gets instruction: "You MUST provide a complete final answer now. Do NOT use the 'ask_for_clarifying_information' tool. Do NOT ask any follow-up questions."
  - Post-processing skips all `needs_more_info` detection — answer is returned as-is
  - If LLM still outputs `[NEEDS_INFO]`, the prefix is stripped and the rest is treated as the answer

### Background Legal Info Extraction
- Every chat exchange triggers `update_summary_from_exchange` as a `BackgroundTasks` in the route handler
- Extracts legal facts from the user prompt + AI response using an LLM
- Merges into the existing `conversation_summaries` entry
- Newer data overrides older data; non-conflicting facts are preserved
- Runs after the HTTP response is returned — never blocks the user
- File: `ai_engine/services/legal_info_extractor.py`

### Current Question Priority
- ALL system prompts (RAG, summary, generic, agent) start with:
  `"Your primary focus is the user's most recent question at the end of the conversation. Use conversation history, summaries, and legal documents only as supporting context. Do not let historical context override or distract from answering the user's latest query."`
- This prevents the LLM from responding to historical context instead of the current question

### File Upload + Intake Gate
- When a file is uploaded, the intake gate (`precheck_needed_info_intake`) is SKIPPED
- Rationale: the uploaded file provides context for the query; asking for more info is premature
- The LLM receives the file content + RAG results and can answer directly
- Agentic flow: no separate intake gate; the agent has file content via `set_uploaded_file_content`

### Citations — Only When RAG Is Actually Used
- The RAG system prompt ends with: "If you used information from the legal documents above in your answer, you MUST end your response with the token `[USED_RAG_CONTEXT]`."
- After the LLM responds:
  - If `[USED_RAG_CONTEXT]` is present → keep citations, strip the token from the answer
  - If absent → clear citations to `[]`
- Agentic flow: `rag_used` flag is returned from `run_legal_assistant_agent`; citations cleared when `False`

## Session History (May 24)

### Embedding Model Decision (Resolved May 25 → May 25 v2)
- Switched to `bge-m3` via Ollama (567M / ~1.2GB, 1024-dim, 8192 context, 100+ languages)
- Best multilingual quality for retrieval — handles German→German and cross-lingual queries
- Battle-tested on Ollama with no known hang issues; fits 16GB Mac alongside LLM
- Deleted old `faiss_index/` — embeddings from `qwen3-embedding:0.6b` are incompatible with `bge-m3`
- Translation-to-German workaround removed permanently — bge-m3 handles multilingual natively
- Need to re-upload documents via admin endpoint to rebuild FAISS index

### Changes Made This Session

#### Embedding Model Switch (May 25 — bge-m3)
- `vector_store.py`: `qwen3-embedding:0.6b` → `bge-m3`
- Deleted `faiss_index/documents/index.faiss` and `index.pkl` (incompatible embeddings)

#### Prompt Refactoring (commit `0430f8b`)
- **prompt_builder.py**: 
  - Added `INTAKE_GATE_PROMPT`, `NORMALIZE_CONTRACT_PROMPT`, `REFINE_QUESTIONS_PROMPT` constants (moved from inline in `ai_service.py`)
  - Added `_LANGUAGE_MATCH_INSTRUCTION` constant for stronger language adherence
  - Added builder functions: `build_intake_gate_context()`, `build_normalize_context()`, `build_refine_context()`
  - New function: `build_summary_message(stored_summary)` → returns `SystemMessage | None`
  - Simplified `build_system_message()` — removed `stored_summary` and `user_prompt` params, added `language` param
  - Removed binary `detect_language()` function (was Arabic/English-only)
- **ai_service.py**:
  - Context assembly: summary is now appended as a separate `SystemMessage` via `build_summary_message()` instead of being embedded in the system prompt
  - Citations: check `retrieved_docs` length directly rather than checking for RAG msg presence

#### Language Detection Fix (commit `04a4771`)
- Extended legal info extractor prompt to support any language (not just "Arabic" or "English")

#### Agentic JSON Fallback (commit `190a820`)
- Broadened needs_info JSON detection in `main_agent.py` to catch responses containing `"needs_more_info"` even without leading `{`


### Auth Token Bugs (JWT 500 errors)
- Known issue: Login/auth sometimes returns 500 or `detail: null` — likely a JWT/cookie deserialization issue in `backend/core/auth.py`
- Workaround: clear browser cookies and re-login
- Fix not yet applied

### Todos (Next Session)

#### Delete Failed Embedding Files
- When a file upload results in `embedding_status: "error"`, allow admin to delete the file record + physical file
- Add a delete endpoint or a "Delete" button in the upload result modal

#### Create Playwright Testing Skill
- Create `.opencode/skills/playwright-testing/SKILL.md` with setup, conventions, patterns, and run commands
- Install `@playwright/test` as a dev dependency in `frontend/`

#### Async Fix — Blocking Event Loop
- **Problem**: `process_chat()` is `async def` but all I/O is synchronous
- **Files**: `ai_engine/services/ai_service.py`, `ai_engine/agent/core/main_agent.py`
- **Changes needed**:
  - `llm.invoke()` → `await llm.ainvoke()` 
  - `similarity_search()` → wrap in `asyncio.to_thread()`
  - `normalizer_llm.invoke()` → `await parser.ainvoke()` everywhere
  - `normalize_response_contract()`, `refine_needed_info_questions()`, `precheck_needed_info_intake()` → make `async def`

### Workflow Rule
- Always ask the user before changing anything — never assume