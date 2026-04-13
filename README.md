# AI Chat API

A FastAPI-based AI chat application with **horizontal separation** architecture - splitting the API layer (`backend/`) from the AI engine (`ai_engine/`) with separate databases.

## Architecture Overview

```
project/
│
├── backend/              # API Layer (HTTP, Auth, Users)
│   ├── api/
│   │   ├── v1/
│   │   │   ├── routes_chat.py      # Chat endpoints
│   │   │   ├── routes_admin.py     # Auth/admin endpoints
│   │   │   └── health.py           # Health check
│   │   └── dependencies.py
│   ├── core/
│   │   ├── auth.py                 # JWT authentication
│   │   ├── config.py               # Configuration
│   │   ├── logging_config.py       # Logging setup
│   │   └── security.py             # Security utilities
│   ├── db/
│   │   └── api/                    # API Database (users, auth)
│   │       ├── sqlite.py           # Connection: api.db
│   │       ├── models.py           # UserModel
│   │       └── migrations/
│   ├── schemas/
│   │   ├── user.py, chat.py, ai.py, rag.py, common.py
│   └── services/
│       └── admin_service.py
│
├── ai_engine/            # AI Layer (LLM, Chains, History)
│   ├── models/           # LLM configurations
│   ├── chains/           # LangChain chains
│   ├── prompts/          # Prompt templates
│   ├── tools/            # Agent tools
│   ├── history/          # Chat history backends
│   ├── db/               # AI Database (chat history)
│   │   ├── sqlite.py     # Connection: ai.db
│   │   ├── models.py     # ConversationSummaryModel
│   │   └── migrations/
│   └── services/         # AI services
│       ├── ai_service.py, chat_history_service.py,
│       ├── summarization_service.py, token_counter.py,
│       └── rag_service.py
│
├── tests/                # Test files
├── main.py               # Application entry point
└── requirements.txt
```

## Why Split Architecture?

### Backend (`backend/`)
- **API Database** (`api.db`): Users, authentication, sessions
- Small, critical data requiring backups
- Long-term retention required

### AI Engine (`ai_engine/`)
- **AI Database** (`ai.db`): Chat history, conversation summaries, RAG documents
- Can grow very large (chat histories accumulate)
- Different retention policies (can purge old chats)
- Isolated from auth system for performance

### Benefits
- **Independent scaling**: Heavy chat queries don't slow auth lookups
- **Different backup strategies**: Users must be backed up; chat history can be ephemeral
- **Team separation**: Backend and AI teams can work independently
- **Microservice-ready**: Easy to extract `ai_engine` as separate service later

## Project Structure

```
project/
│
├── app/
│   ├── api/
│   │   ├── v1/
│   │   │   ├── routes_chat.py      # Chat endpoints
│   │   │   ├── routes_admin.py     # Admin/auth endpoints
│   │   │   └── health.py           # Health check endpoints
│   │   └── dependencies.py         # FastAPI dependencies
│   │
│   ├── core/
│   │   ├── auth.py                 # JWT authentication logic
│   │   ├── config.py               # Application configuration
│   │   ├── logging_config.py       # Logging setup
│   │   └── security.py             # Security utilities
│   │
│   ├── llm/                        # LangChain LLM components
│   │   ├── models/
│   │   │   └── chat_models.py      # LLM model configurations
│   │   ├── prompts/
│   │   │   ├── chat_prompt.py      # Chat prompt templates
│   │   │   └── rag_prompt.py       # RAG prompt templates
│   │   ├── chains/
│   │   │   ├── chat_chain.py       # Chat chain implementations
│   │   │   ├── rag_chain.py        # RAG chain implementations
│   │   │   └── agent_chain.py      # Agent chain implementations
│   │   ├── tools/
│   │   │   ├── search_tool.py      # Web search tool
│   │   │   └── db_tool.py          # Database query tool
│   │   └── history/
│   │       ├── sqlite_history.py   # SQLite chat history
│   │       └── redis_history.py    # Redis chat history
│   │
│   ├── db/                         # Database layer
│   │   ├── sqlite.py               # SQLite connection & session
│   │   ├── models.py               # SQLAlchemy models
│   │   ├── conversation_summary.py # Conversation summary model
│   │   └── migrations/             # Database migrations
│   │
│   ├── services/
│   │   ├── ai_service.py           # Main AI chat service
│   │   ├── chat_history_service.py # Chat history management
│   │   ├── summarization_service.py# Conversation summarization
│   │   ├── token_counter.py        # Token counting utilities
│   │   ├── rag_service.py          # RAG service
│   │   └── admin_service.py        # Admin service
│   │
│   ├── schemas/
│   │   ├── chat.py                 # Chat schemas
│   │   ├── ai.py                   # AI request/response schemas
│   │   ├── user.py                 # User schemas
│   │   ├── rag.py                  # RAG schemas
│   │   └── common.py               # Common schemas
│   │
│   ├── main.py                     # FastAPI application factory
│   └── __init__.py
│
├── tests/
│   ├── test_chat.py                # Chat tests
│   ├── test_rag.py                 # RAG tests
│   └── test_api.py                 # API tests
│
├── requirements.txt                # Dependencies
└── README.md                       # This file
```

## Features

- **AI Chat**: Chat with OpenAI GPT models with persistent message history
- **Context Management**: Intelligent summarization to manage token costs
- **RAG Support**: Retrieval-Augmented Generation for document-based Q&A
- **Agent Chains**: Tool-using AI agents for complex tasks
- **JWT Authentication**: Secure user authentication with cookies
- **SQLite Database**: User and chat history persistence

## Setup

1. Create a virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create a `.env` file:
```
OPENAI_API_KEY=your_openai_api_key
SECRET_KEY=your_secret_key_for_jwt
DATABASE_URL=sqlite:///./app.db
```

4. Run the application:
```bash
uvicorn main:app --reload
```

## API Endpoints

- `GET /` - Welcome message
- `GET /docs` - Swagger UI documentation
- `GET /health` - Health check
- `POST /api/v1/auth/register` - User registration
- `POST /api/v1/auth/login` - User login
- `POST /api/v1/auth/logout` - User logout
- `POST /api/v1/chat/chat` - Chat with AI (authenticated)
- `GET /api/v1/chat/history` - Get chat history (authenticated)

## Testing

Run tests with pytest:
```bash
pytest tests/
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key | Required |
| `SECRET_KEY` | JWT secret key | Required |
| `DATABASE_URL` | Database connection string | `sqlite:///./app.db` |
| `OPENAI_MODEL` | OpenAI model to use | `gpt-4o-mini` |
| `DEBUG` | Enable debug mode | `false` |
# AI-Project
