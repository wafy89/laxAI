"""Main FastAPI application entry point.

Uses split architecture: backend/ (API layer) + ai_engine/ (AI layer)
"""
from dotenv import load_dotenv
load_dotenv()  # Load .env before any imports that use OpenAI

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ai_engine.db.sqlite import engine as ai_engine, Base as AiBase
from ai_engine.db.models import ChatSessionModel, ConversationSummaryModel  # noqa: ensure tables created
from backend.api.v1 import routes_chat, routes_admin, routes_files, health, routes_user, routes_facts
from backend.db.api.sqlite import engine as api_engine, Base as ApiBase

# Create database tables
ApiBase.metadata.create_all(bind=api_engine)
AiBase.metadata.create_all(bind=ai_engine)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AI Chat API",
        version="1.0.0",
        description="AI-powered chat API with split backend/ai_engine architecture"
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
