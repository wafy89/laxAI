# LexAI Project Summary

## Overview

LexAI is a legal assistant web application built with FastAPI (Python) and React (TypeScript). It provides an AI-powered chat interface for German legal document queries, featuring both legacy and agentic chat modes, RAG (Retrieval-Augmented Generation) for document search, file upload with vector embeddings, user fact management, and token cost tracking.

**Recent Changes**: Major cloud migration completed — switched from dual SQLite databases to single PostgreSQL (Neon) database, replaced FAISS with PGVector, added Docker deployment support, and improved admin panel performance.

---

## Key Files

### Backend (Python/FastAPI)

| File | Purpose |
|------|---------|
| `main.py` | Entry point — creates FastAPI app, mounts routers, serves frontend static files, starts background cleanup task |
| `backend/core/auth.py` | JWT authentication (HS256, 30min access / 7-day refresh), bcrypt password hashing |
| `backend/db/engine.py` | Shared SQLAlchemy engine for both layers (NEON_DATABASE_URL or sqlite fallback) |
| `backend/db/api/models.py` | User, UploadedFile, AppConfig models |
| `backend/api/v1/routes_user.py` | Auth endpoints: register, login, logout, /me, refresh |
| `backend/api/v1/routes_chat.py` | Chat endpoints: legacy + agentic chat, history, sessions, facts, privacy |
| `backend/api/v1/routes_admin.py` | Admin endpoints: file upload/embed, cost summary, model config, vector store info |
| `backend/services/embedding_service.py` | Background PGVector embedding with timeout, delegates to RAG service |
| `backend/services/file_storage.py` | Cloudflare R2 storage with local filesystem fallback |
| `backend/services/rate_limiter.py` | In-memory sliding window: 20 req/hr per user, 50 req/5min global |

### AI Engine Layer

| File | Purpose |
|------|---------|
| `ai_engine/db/models.py` | AI-layer models: ChatSession, ConversationSummary, TokenUsage, UserFact, SessionFactExclusion, AppConfig, DocumentEmbedding |
| `ai_engine/db/vector_store.py` | PGVectorStore for embeddings (no-op fallback for SQLite mode), uses FastEmbed multilingual-e5-small (384-dim) |
| `ai_engine/agent/core/main_agent.py` | LangChain agent executor with tool-calling agent |
| `ai_engine/agent/tools/rag_tools.py` | `search_german_legal_documents` tool |
| `ai_engine/agent/tools/clarification_tools.py` | `ask_for_clarifying_information` tool |
| `ai_engine/services/llm_factory.py` | Lazy-cached LLM factory per role (chat/extractor), configurable via AppConfig |
| `ai_engine/services/cost_tracker.py` | Token cost tracking with tokencost library, writes to TokenUsage table |
| `ai_engine/services/chat_history_service.py` | LangChain SQLChatMessageHistory wrapper with dedup |
| `ai_engine/services/fact_service.py` | User fact CRUD + per-session exclusion logic |
| `ai_engine/services/session_service.py` | Private session cleanup (auto-clear after 1h inactivity) |

### Frontend (React/Vite)

| File | Purpose |
|------|---------|
| `frontend/src/App.tsx` | React Router setup with routes for chat, admin, saved-info, login, register |
| `frontend/src/contexts/AuthContext.tsx` | Auth state management with localStorage cache and /me sync |
| `frontend/src/contexts/ThemeContext.tsx` | Dark/light theme toggle with localStorage persistence |
| `frontend/src/pages/Chat.tsx` | Main chat interface with session dropdown, facts panel, file upload, private mode |
| `frontend/src/pages/Admin.tsx` | Admin dashboard with tabs: cost tracking, file upload, embedding status |
| `frontend/src/components/admin/CostDashboard.tsx` | Cost overview, charts, model configuration |
| `frontend/src/api/client.ts` | Axios instance with 401 refresh interceptor |
| `frontend/src/api/chat.ts` | Chat API wrappers: send message, get history, sessions, facts, privacy |
| `frontend/src/types/index.ts` | TypeScript interfaces for User, ChatResponse, Citation, ChatSession, etc. |

### Deployment

| File | Purpose |
|------|---------|
| `Dockerfile` | Multi-stage build: Node frontend + Python backend |
| `compose.yaml` | Docker Compose with volume for uploads |
| `render.yaml` | Render.com deployment config |
| `deploy/lexai.service` | systemd service file for on-premise deployment |

---

## Architecture

### Two-Layer Architecture (Single Database)

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (React/Vite)                │
│              Port 5173 (dev) / Served by FastAPI (prod)      │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP /api/v1
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                         │
│  ┌──────────────┐  ┌─────────────┐  ┌──────────────────┐   │
│  │   Auth/API   │  │   Chat/RAG  │  │   Admin Upload   │   │
│  │  /api/auth   │  │  /api/chat  │  │  /api/admin      │   │
│  └──────────────┘  └─────────────┘  └──────────────────┘   │
└──────────────────────┬──────────────────────────────────────┘
                       │ SQLAlchemy
                       ▼
┌─────────────────────────────────────────────────────────────┐
│            PostgreSQL (Neon) / SQLite (local dev)           │
│  ┌──────────────────────┐  ┌──────────────────────────┐    │
│  │  API Tables          │  │  AI Tables               │    │
│  │  - users             │  │  - chat_sessions         │    │
│  │  - uploaded_files    │  │  - conversation_summaries│    │
│  │  - app_config        │  │  - message_store         │    │
│  │  - token_usage       │  │  - user_facts            │    │
│  └──────────────────────┘  │  - document_embeddings   │    │
│                            └──────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                       ▲
                       │ PGVectorStore (langchain-postgres)
            ┌──────────┴──────────┐
            │  Embedding Model    │
            │  FastEmbed (384-dim)│
            └─────────────────────┘
```

### Key Design Decisions

1. **Single Database**: Both backend and ai_engine share one PostgreSQL database (Neon in prod, SQLite in dev). The engine lives in `backend/db/engine.py` and is imported by both layers.

2. **LLM Factory**: LLMs are created lazily and cached per role (`chat`, `extractor`). Model names are configurable at runtime via the `AppConfig` table. Hot reload via `reload_llm(role)`.

3. **Vector Store**: PGVectorStore replaces FAISS. Uses `intfloat/multilingual-e5-small` embeddings (384-dim) via FastEmbed (no PyTorch dependency). Falls back to no-op in SQLite mode.

4. **File Storage**: Cloudflare R2 in production (auto-detected via env vars), local filesystem (`uploads/`) in development.

5. **Rate Limiting**: In-memory sliding window: 20 requests/hour per user, 50 requests/5min global. Resets on restart.

6. **Private Sessions**: Sessions can be marked private — chat history auto-clears after 1 hour of inactivity. Background task runs every 5 minutes.

---

## Dependencies

### Backend (Python)

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | >=0.115.0 | Web framework |
| uvicorn | >=0.30.0 | ASGI server |
| sqlalchemy | >=2.0.0 | ORM |
| psycopg2-binary | >=2.9.0 | PostgreSQL driver |
| langchain | >=0.3.0 | LLM framework |
| langchain-core | >=0.3.0 | LangChain core |
| langchain-community | >=0.3.0 | Community integrations |
| langchain-groq | >=0.2.0 | Groq LLM provider |
| langchain-postgres | >=0.0.0 | PGVector store |
| fastembed | >=0.5.0 | Fast embeddings (no torch) |
| pypdf | >=6.11.0 | PDF text extraction |
| python-jose | >=3.3.0 | JWT encoding/decoding |
| bcrypt | >=4.1.0 | Password hashing |
| python-multipart | >=0.0.9 | Form data parsing |
| python-dotenv | >=1.0.0 | Environment variables |
| tokencost | latest | Token cost calculation |
| email-validator | >=2.0.0 | Email validation |
| boto3 | >=1.34.0 | Cloudflare R2 (S3-compatible) |

### Frontend (Node.js)

| Package | Version | Purpose |
|---------|---------|---------|
| react | ^19.0.0 | UI framework |
| react-dom | ^19.0.0 | React DOM |
| react-router-dom | ^7.0.0 | Routing |
| vite | ^8.0.0 | Build tool |
| typescript | ^6.0.0 | Type safety |
| tailwindcss | ^4.0.0 | Styling |
| axios | ^1.7.0 | HTTP client |
| clsx | ^2.1.0 | Conditional classes |
| react-pdf | ^9.2.0 | PDF rendering |

---

## Git Changes by Feature

### [cloud-migration] Database Migration: SQLite → PostgreSQL

| Commit | Description |
|--------|-------------|
| `5139ab0` | Create shared PostgreSQL engine, remove SQLite, update all imports |
| `a6bf283` | Replace FAISS with PGVectorStore, update embedding service + admin endpoint |
| `72f9314` | Add langchain-postgres, psycopg2-binary, boto3; remove faiss-cpu, langfuse |
| `b3c1bf1` | Remove @retry_on_lock decorator (PostgreSQL handles concurrency) |

**Files Changed**:
- `backend/db/engine.py` — single shared engine for PostgreSQL
- `ai_engine/db/vector_store.py` — PGVectorStore replacing FAISS
- `ai_engine/db/models.py` — removed separate sqlite engine import
- `requirements.txt` — swapped dependencies

---

### [cloud-migration] Storage & Deployment

| Commit | Description |
|--------|-------------|
| `09b48c8` | Add R2 file storage with local fallback, update admin/file routes |
| `bc6e66b` | Tighten CORS to CORS_ORIGIN env var, clean up imports |
| `e1f0700` | Mount frontend/dist/ via StaticFiles, add SPA catch-all |
| `a6f05e5` | Add in-memory sliding window rate limiter |

**Files Changed**:
- `backend/services/file_storage.py` — new R2 + local storage
- `backend/services/rate_limiter.py` — new rate limiter
- `main.py` — CORS, static files, SPA catch-all
- `backend/api/v1/routes_files.py` — updated for new storage

**New Files**:
- `Dockerfile` — multi-stage Node + Python build
- `compose.yaml` — Docker Compose config
- `render.yaml` — Render.com deployment
- `deploy/lexai.service` — systemd service
- `.dockerignore` — Docker ignore rules

---

### [cloud-migration] Agent & Session Improvements

| Commit | Description |
|--------|-------------|
| `a2daf9d` | Remove _session_files in-memory dict, scan chat history instead |
| `98c2d73` | Store real chunk count on UploadedFileModel, use in vector-store-info |
| `a7c746f` | Add legal_units to vector-store-info response |
| `77ac3aa` | Fix vector-store-info to show file chunks from UploadedFileModel in SQLite mode |
| `03fd2f6` | Fix upload shadowing, vector-store no-op for SQLite, handle PGEngine async import |
| `f269b72` | Safety: raise clear errors on cloud service failures |

**Files Changed**:
- `ai_engine/agent/core/main_agent.py` — removed _session_files dependency
- `ai_engine/db/vector_store.py` — chunk count tracking, no-op for SQLite
- `backend/services/embedding_service.py` — chunk count in background embedding
- `backend/api/v1/routes_admin.py` — vector-store-info endpoint updates

---

### [redesign] UI Theme Redesign

| Commit | Description |
|--------|-------------|
| `6b318a6` | Dark/light theme toggle with localStorage persistence |
| `2dcf7b8` | Warm light mode palette (Anthropic-inspired) |
| `d1ba25f` | Replace cyan palette with navy, remove gradients/glows, enlarge logo, narrow chat |
| `17559e3` | Merge redesign theme |

**Files Changed**:
- `frontend/src/contexts/ThemeContext.tsx` — new theme context
- `frontend/src/index.css` — CSS variables for warm/navy palette
- `frontend/src/components/layout/Sidebar.tsx` — navy accent colors
- `frontend/src/pages/Chat.tsx` — layout adjustments
- `frontend/src/components/chat/ChatMessage.tsx` — styling updates
- `frontend/src/components/ui/*` — component styling updates

---

### [performance] Admin Panel Optimization

| Status | Description |
|--------|-------------|
| **Modified** | `ai_engine/services/llm_factory.py` — `get_active_models()` now uses 1 DB session instead of 2 |
| **Modified** | `ai_engine/services/cost_tracker.py` — new `get_cost_summary_full()` combines summary + monthly into single query |
| **Modified** | `backend/api/v1/routes_admin.py` — cost-summary endpoint uses combined function |
| **Modified** | `frontend/src/contexts/AuthContext.tsx` — preserve localStorage on network error (don't force logout) |

**Impact**: Admin panel load time reduced from ~3.8s to ~2.7s by cutting DB sessions from 4 to 2 per request.

---

### [docs] Documentation Updates

| Status | Description |
|--------|-------------|
| **Modified** | `AGENTS.md` — Updated architecture docs: single DB, new tables, deployment info, env vars |
| **Modified** | `.env.example` — Simplified: removed Ollama, R2, kept Neon + CORS_ORIGIN |
| **Modified** | `requirements.txt` — Replaced `langchain-ollama` with `fastembed` |
| **New** | `opencode.json` — OpenCode AI agent configuration |

---

## Environment Variables

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `GROQ_API_KEY` | Yes | — | LLM provider (Groq) |
| `SECRET_KEY` | Yes | — | JWT signing |
| `NEON_DATABASE_URL` | No | `sqlite:///./dev.db` | PostgreSQL DB (required for production) |
| `CORS_ORIGIN` | No | `*` | CORS allowed origin |
| `R2_ACCOUNT_ID` | No | — | Cloudflare R2 (production file storage) |
| `R2_ACCESS_KEY_ID` | No | — | Cloudflare R2 |
| `R2_SECRET_ACCESS_KEY` | No | — | Cloudflare R2 |
| `R2_BUCKET_NAME` | No | — | Cloudflare R2 |

---

## Current State

- **Backend**: Running on `localhost:8000` with uvicorn
- **Frontend**: Running on `localhost:5173` with Vite dev server
- **Database**: Currently using Neon PostgreSQL (set in `.env`). For local dev speed, comment out `NEON_DATABASE_URL` to use SQLite.
- **Uncommitted Changes**: 9 modified files + 6 new files (Docker, compose, render, deploy, opencode config)
