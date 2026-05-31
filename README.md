# AI Chat API

FastAPI-based AI legal-assistant chat app with a two-layer architecture and separate SQLite databases.

## Architecture

```
project/
├── main.py                     # Entry point: FastAPI app, CORS, routers, DB init
├── backend/                    # API & Auth layer (api.db)
│   ├── api/v1/
│   │   ├── routes_chat.py      # Chat endpoints (legacy + agentic)
│   │   ├── routes_user.py      # Register, login, logout, refresh
│   │   ├── routes_admin.py     # Upload/delete/reembed files, vector store info
│   │   ├── routes_files.py     # File download by ID
│   │   └── health.py           # Health check
│   ├── core/
│   │   └── auth.py             # JWT (HS256, 30min), bcrypt, role deps
│   ├── db/api/
│   │   ├── sqlite.py           # Engine & session: api.db
│   │   └── models.py           # UserModel, UploadedFileModel
│   ├── schemas/
│   │   ├── user.py, chat.py, ai.py
│   └── services/
│       └── embedding_service.py # Background FAISS embedding + deletion
├── ai_engine/                  # AI Logic layer (ai.db)
│   ├── agent/
│   │   ├── core/main_agent.py         # Agent executor + run_legal_assistant_agent
│   │   └── tools/                      # LangChain tools
│   │       ├── rag_tools.py            # search_german_legal_documents
│   │       ├── file_tools.py           # get_uploaded_file_content_tool
│   │       └── clarification_tools.py  # ask_for_clarifying_information
│   ├── services/
│   │   ├── ai_service.py              # Legacy chat orchestration
│   │   ├── agentic_ai_service.py      # Agentic chat orchestration
│   │   ├── chat_history_service.py    # LangChain SQLChatMessageHistory wrapper
│   │   ├── session_service.py         # Chat session CRUD
│   │   ├── summarization_service.py   # Conversation summary CRUD
│   │   ├── legal_info_extractor.py    # Background legal-fact extraction
│   │   ├── rag_service.py             # PDF/txt processing, German law splitting
│   │   ├── file_context_service.py    # Chat file upload validation + extraction
│   │   └── langfuse_service.py        # Langfuse tracing (4.x)
│   ├── prompts/
│   │   ├── prompt_builder.py          # Legacy prompt assembly
│   │   └── agent_prompts/agent_system_prompt.py  # Static agent prompt
│   ├── db/
│   │   ├── sqlite.py                  # Engine + @retry_on_lock: ai.db
│   │   ├── models.py                  # ChatSessionModel, ConversationSummaryModel
│   │   └── vector_store.py            # FAISS store factory (bge-m3 via Ollama)
├── faiss_index/               # FAISS vector store (gitignored)
├── uploads/                   # Uploaded files (gitignored)
├── AGENTS.md                  # Operating guidelines for AI agents
└── requirements.txt
```

## Why Two Databases?

| | api.db | ai.db |
|---|---|---|
| **Contents** | users, uploaded_files | chat_history, sessions, summaries |
| **Size** | Small, stable | Can grow large |
| **Backup** | Critical | Ephemeral, purgeable |
| **Layer** | backend/ | ai_engine/ |

Keeps auth fast and independent of chat history.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill GROQ_API_KEY and SECRET_KEY
uvicorn main:app --reload
```

## Env Vars
| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | — | Groq API key (free at console.groq.com, required) |
| `SECRET_KEY` | — | JWT signing key (required) |
| `API_DATABASE_URL` | `sqlite:///./api.db` | API database |
| `AI_DATABASE_URL` | `sqlite:///./ai.db` | AI database |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama for bge-m3 embeddings |

## API

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | / | — | Welcome |
| GET | /docs | — | Swagger UI |
| GET | /health | — | Health check |
| POST | /api/v1/auth/register | — | Register |
| POST | /api/v1/auth/login | — | Login → JWT cookie |
| POST | /api/v1/auth/logout | — | Clear JWT cookie |
| POST | /api/v1/chat/ | JWT | Legacy chat |
| POST | /api/v1/chat/agentic | JWT | Agent-based chat |
| GET | /api/v1/chat/history | JWT | Chat history |
| GET | /api/v1/chat/health | — | AI configured? |
| POST | /api/v1/admin/upload | Admin | Upload + embed in FAISS |
| GET | /api/v1/admin/vector-store-info | Admin | Debug vector store |

## Requirements

- Python 3.10+
- Ollama with `bge-m3` model for FAISS embeddings
- OpenAI API key with GPT-4o-mini access
