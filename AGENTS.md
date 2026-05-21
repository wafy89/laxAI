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
- Env vars: OPENAI_API_KEY (required), SECRET_KEY (required)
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