"""Main FastAPI application entry point.

Uses split architecture: backend/ (API layer) + ai_engine/ (AI layer)
"""
import asyncio
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()  # Load .env before any imports that use OpenAI

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ai_engine.db.sqlite import engine as ai_engine, Base as AiBase
from ai_engine.db.models import ChatSessionModel, ConversationSummaryModel  # noqa: ensure tables created
from ai_engine.services.session_service import clear_stale_private_sessions
from backend.api.v1 import routes_chat, routes_admin, routes_files, health, routes_user, routes_facts
from backend.db.api.sqlite import engine as api_engine, Base as ApiBase

# Create database tables
ApiBase.metadata.create_all(bind=api_engine)
AiBase.metadata.create_all(bind=ai_engine)

# Migration: add is_private column if missing (existing databases)
with ai_engine.connect() as conn:
    from sqlalchemy import inspect, text
    inspector = inspect(conn)
    columns = [c["name"] for c in inspector.get_columns("chat_sessions")]
    if "is_private" not in columns:
        conn.execute(text("ALTER TABLE chat_sessions ADD COLUMN is_private BOOLEAN NOT NULL DEFAULT 0"))
        conn.commit()

# Migration: add session_id column to user_facts if missing
with ai_engine.connect() as conn:
    inspector = inspect(conn)
    fact_columns = [c["name"] for c in inspector.get_columns("user_facts")]
    if "session_id" not in fact_columns:
        conn.execute(text("ALTER TABLE user_facts ADD COLUMN session_id VARCHAR"))
        conn.commit()


async def _periodic_private_cleanup(interval: int = 300):
    """Every 5 minutes, clear private sessions inactive for >1 hour."""
    while True:
        try:
            await asyncio.sleep(interval)
            cleared = clear_stale_private_sessions()
            if cleared:
                print(f"Cleaned {cleared} stale private session(s)")
        except asyncio.CancelledError:
            break
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_periodic_private_cleanup())
    yield
    task.cancel()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AI Chat API",
        version="1.0.0",
        description="AI-powered chat API with split backend/ai_engine architecture",
        lifespan=lifespan,
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routers
    app.include_router(health.router, prefix="/health", tags=["Health"])
    app.include_router(routes_user.router, prefix="/api/v1/auth", tags=["Authentication"])
    app.include_router(routes_chat.router, prefix="/api/v1/chat", tags=["Chat"])
    app.include_router(routes_admin.router, prefix="/api/v1/admin", tags=["Admin"])
    app.include_router(routes_files.router, prefix="/api/v1/files", tags=["Files"])
    app.include_router(routes_facts.router, prefix="/api/v1/chat", tags=["Facts"])

    @app.get("/")
    def root():
        return {
            "message": "Welcome to AI Chat API",
            "version": "1.0.0",
            "architecture": "backend + ai_engine",
            "docs": "/docs"
        }

    return app


# Global app instance
app = create_app()
