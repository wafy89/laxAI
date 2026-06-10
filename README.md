# LexAI — AI-Powered German Legal Assistant

An intelligent chat application for German legal guidance. Upload legal documents, ask questions in natural language, and get AI-powered answers with citations from verified sources.

> **Note on performance:** This app runs on free-tier services (Render, Groq, Neon). Response times can be slower than paid alternatives — especially on the first request after inactivity (cold start ~5-10s). The LLM models used (llama-3.3-70b-versatile, llama-3.1-8b-instant) are also free-tier. Responses are typically generated within 3-8 seconds.

Built through iterative AI-assisted development (vibe coding). The system architecture, database design, LLM pipeline, and deployment configuration were designed and refined by me.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | FastAPI (Python 3.12), SQLAlchemy |
| **Database** | Neon PostgreSQL (serverless), PGVector |
| **AI / LLM** | LangChain + Groq (llama-3.3-70b-versatile, llama-3.1-8b-instant) |
| **Embeddings** | FastEmbed (paraphrase-multilingual-MiniLM-L12-v2, 384-dim) |
| **Frontend** | React 19, Vite 8, Tailwind CSS 4, TypeScript 6 |
| **File Storage** | Cloudflare R2 (falls back to local filesystem in dev) |
| **Auth** | JWT (HS256, 30 min access / 7 day refresh) |

---

## Features

- **Legal Chat** — Ask questions about German law, residency, visas, and more
- **RAG-Powered Search** — Automatically retrieves and cites relevant legal documents
- **File Upload & Embedding** — Upload PDFs and text files; chunked and embedded into vector store
- **User Fact Memory** — Extracts and remembers facts across sessions (language, profile, topics)
- **Session Management** — Multiple chat sessions, renamable, with private mode (auto-clears after 1h)
- **Admin Dashboard** — Upload/manage documents, view token costs by model/user/operation, configure AI models and all system prompts
- **Adjustable Prompts** — All system prompts configurable via Admin UI with version history; restore previous versions anytime
- **Cost Tracking** — Per-call token usage and cost logged to database
- **Rate Limiting** — 20 requests/hr per user, 50 requests/5 min global (in-memory)

---

## Quick Start

### Prerequisites
- Python 3.12+
- Node.js 20+
- A Neon PostgreSQL database
- A Groq API key

### Backend

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # configure your environment variables
uvicorn main:app --reload
```

Open http://localhost:8000/docs for the Swagger API.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies `/api/*` and `/uploads/*` to `:8000`. Open http://localhost:5173.

---

## Deployment

### 1. Build the Frontend

```bash
cd frontend
npm install
npm run build     # outputs to frontend/dist/
```

### 2. Configure Environment

Set the environment variables listed in `.env.example` on your deployment platform.

### 3. Start the Server

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

The app automatically detects `frontend/dist/` and serves it as a static site. API routes and `/docs` take precedence over frontend routes.

### 4. Recommended Platform

- **Render** — Web Service from GitHub repo, Python runtime, start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Railway** — Similar setup, auto-detects Python project
- **Fly.io** — Dockerfile-based, good for EU regions

---

## Architecture

```
project/
├── main.py                          # FastAPI app, CORS, lifecycle
├── backend/                         # API & Auth layer
│   ├── api/v1/                      # Route handlers
│   │   ├── routes_chat.py           # Chat (legacy), sessions, facts
│   │   ├── routes_admin.py          # Upload, files, cost summary, models
│   │   ├── routes_user.py           # Auth (register, login, logout)
│   │   ├── routes_files.py          # File download by ID
│   │   └── routes_facts.py          # Fact CRUD
│   ├── core/
│   │   └── auth.py                  # JWT (HS256), bcrypt, role deps
│   ├── db/
│   │   ├── engine.py                # Shared SQLAlchemy engine + SessionLocal
│   │   └── api/models.py            # UserModel, UploadedFileModel
│   ├── schemas/                     # Pydantic request/response models
│   └── services/
│       ├── embedding_service.py     # Background file embedding
│       ├── file_storage.py          # R2 + local filesystem fallback
│       └── rate_limiter.py          # In-memory sliding window
├── ai_engine/                       # AI logic layer
│   ├── services/
│   │   ├── ai_service.py            # Chat orchestration
│   │   ├── prompt_service.py        # Configurable prompts with version history
│   │   ├── llm_factory.py           # LLM factory, runtime model switching
│   │   ├── cost_tracker.py          # Token usage + cost tracking
│   │   ├── fact_service.py          # User fact CRUD + session resolution
│   │   ├── session_service.py       # Chat session CRUD
│   │   ├── chat_history_service.py  # SQLChatMessageHistory wrapper
│   │   ├── summarization_service.py # Conversation summary CRUD
│   │   ├── legal_info_extractor.py  # Background fact extraction
│   │   └── langfuse_service.py      # Optional tracing
│   ├── prompts/
│   │   └── prompt_builder.py        # Assembles system messages from configurable sections
│   └── db/
│       ├── models.py                # Chat, facts, token usage models
│       └── vector_store.py          # PGVector store (FastEmbed)
├── frontend/                        # React SPA
│   ├── src/
│   │   ├── pages/                   # Chat, Admin, SavedInfo, Login/Register
│   │   ├── components/              # ChatMessage, ChatInput, FileViewer, etc.
│   │   ├── api/                     # Axios API client
│   │   ├── contexts/                # Auth context
│   │   └── types/                   # TypeScript interfaces
│   └── dist/                        # Production build (gitignored)
└── requirements.txt
```

---

## API Overview

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/auth/register` | — | Register a new user |
| POST | `/api/v1/auth/login` | — | Login, sets JWT cookie |
| POST | `/api/v1/auth/logout` | — | Clear JWT cookie |
| GET | `/api/v1/auth/me` | JWT | Get current user |
| POST | `/api/v1/chat/` | JWT | Send a chat message (legacy) |
| GET | `/api/v1/chat/history` | JWT | Get session chat history |
| GET | `/api/v1/chat/sessions` | JWT | List user's sessions |
| POST | `/api/v1/chat/sessions` | JWT | Create new session |
| GET | `/api/v1/chat/facts` | JWT | Get user facts |
| POST | `/api/v1/admin/upload` | Admin | Upload + embed document |
| GET | `/api/v1/admin/files` | Admin | List uploaded files |
| GET | `/api/v1/admin/cost-summary` | Admin | Token usage + cost breakdown |
| GET | `/api/v1/admin/prompts` | Admin | List all configurable prompts |
| PUT | `/api/v1/admin/prompts` | Admin | Update a prompt (saves old version) |
| GET | `/api/v1/admin/prompts/{key}/versions` | Admin | Version history for a prompt |
| POST | `/api/v1/admin/prompts/{key}/restore/{id}` | Admin | Restore a previous version |
| DELETE | `/api/v1/admin/prompts/{key}` | Admin | Reset prompt to default |
| GET | `/docs` | — | Swagger API docs |

Full API reference available at `/docs` when the server is running.

---

## How Chat Works

Each message triggers two processes:

### Request Path (synchronous to user)
1. Load user facts and session context (cached per session)
2. Retrieve relevant legal documents from vector store (PGVector + FastEmbed)
3. Compose system prompt from 7 configurable sections (role, objective, priority, rules, mode, tone, language)
4. Send context (system prompt + summary + documents + history) to Groq LLM
5. Return answer with citations OR indicate more info needed (`[NEEDS_INFO]`)

### Background Tasks (post-response)
1. Update the conversation summary with new facts
2. Extract structured user facts (language, profile, topics) for future context

### Prompt Configuration
All system prompts are configurable at runtime via the Admin Dashboard → Prompts tab.
Each update saves the old value as a version; previous versions can be restored at any time.

---

## Database

Uses a **single Neon PostgreSQL** database shared between the API layer and AI logic layer.

| Table | Purpose |
|-------|---------|
| `users` | User accounts (email, password hash, role) |
| `uploaded_files` | Uploaded document metadata + embedding status |
| `chat_sessions` | Chat session metadata (title, privacy, timestamps) |
| `chat_history` | LangChain message store (per-session) |
| `user_facts` | Extracted user facts (category, label, content) |
| `session_fact_exclusions` | Facts excluded from a specific session |
| `conversation_summaries` | Text summaries of user conversations |
| `token_usage` | Per-call LLM token usage + cost tracking |
| `app_config` | Runtime configuration (active model names, custom prompts) |
| `prompt_versions` | Version history for configurable prompts |
| `langchain_pg_embedding` | PGVector document embeddings |
| `langchain_pg_collection` | PGVector collection metadata |

---

## Known Limitations

- **In-memory rate limiter** — Resets on server restart. Consider Redis for production at scale.
- **No proper database migrations** — Schema changes run at import time via `ALTER TABLE`. Use Alembic for production-grade migrations.
- **SQLite dev mode is limited** — Vector embeddings and search are no-ops without a PostgreSQL database with the `pgvector` extension.
- **Sync database driver** — Uses `psycopg2` (sync). Async driver (`asyncpg`) is available but not yet integrated for the main engine.
- **Model-specific prompt tuning** — Prompt adjustments made via Admin UI may need different tuning per LLM model.

---

## Cost Optimization

The app has gone through several cost-reduction passes:

- **LLM calls per message:** Reduced from 5-7 to 3 (1 main answer + 2 background extraction)
- **Summary caching:** User fact summaries are cached and reused until facts change
- **Model selection:** Lightweight `llama-3.1-8b-instant` used for background extraction tasks; larger `llama-3.3-70b-versatile` reserved for main chat
- **Cloud region:** Database migrated to the nearest Neon region (eu-central-1) to minimize latency

---

## Verification

```bash
# Backend type check (implicit in import)
python -c "import main; print('Backend OK')"

# Frontend type check
cd frontend && npx tsc -b

# Frontend lint
cd frontend && npm run lint

# Frontend production build
cd frontend && npm run build
```

No test suite exists yet. Verify manually by starting both servers and sending chat messages.
