"""Main FastAPI application entry point.

Uses split architecture: backend/ (API layer) + ai_engine/ (AI layer)
"""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ai_engine.services.session_service import clear_stale_private_sessions
from backend.api.v1 import routes_chat, routes_admin, routes_files, health, routes_user, routes_facts
from backend.db.engine import engine, Base, SessionLocal

Base.metadata.create_all(bind=engine)


def _warm_embeddings_model():
    """Eagerly download and cache the FastEmbed ONNX model at startup.

    Retries up to 3 times with exponential backoff.  Clears a corrupted
    cache (partial download) between attempts so stale blobs don't block
    re-download.
    """
    import time
    import shutil
    from ai_engine.db.vector_store import _IS_SQLITE, get_embeddings_model, _get_cache_dir

    if _IS_SQLITE:
        print("[STARTUP] SQLite mode — skipping embedding model warm-up")
        return

    cache_dir = _get_cache_dir()
    for attempt in range(1, 4):
        print(f"[STARTUP] Warming FastEmbed model (attempt {attempt}/3)...")
        try:
            model = get_embeddings_model()
            _ = model.embed_query("warm-up")
            print("[STARTUP] FastEmbed model ready")
            return
        except Exception as exc:
            print(f"[STARTUP] Attempt {attempt} failed: {exc}")
            if attempt < 3:
                wait = 2 ** attempt
                print(f"[STARTUP] Clearing cache & retrying in {wait}s...")
                shutil.rmtree(cache_dir, ignore_errors=True)
                time.sleep(wait)

    print("[STARTUP] FastEmbed model warm-up failed after 3 attempts (will retry on first use)")


def _cleanup_stale_files():
    """On startup, remove DB records + embeddings for files missing from storage.
    Uses file_exists() which handles both R2 (S3 API) and local filesystem."""
    from backend.db.api.models import UploadedFileModel
    from backend.services.file_storage import file_exists, StorageError

    db = SessionLocal()
    try:
        records = db.query(UploadedFileModel).all()
        cleaned = 0
        skip_cleanup = False
        for rec in records:
            file_path = rec.file_path
            if not file_path:
                try:
                    from backend.services.embedding_service import delete_vector_embeddings
                    delete_vector_embeddings(rec.id)
                except Exception:
                    pass
                db.delete(rec)
                cleaned += 1
                continue
            try:
                exists = file_exists(file_path)
            except StorageError:
                skip_cleanup = True
                print(f"[STARTUP] Skipped stale-file cleanup — storage unavailable for {file_path}")
                continue
            if not exists:
                try:
                    from backend.services.embedding_service import delete_vector_embeddings
                    delete_vector_embeddings(rec.id)
                except Exception:
                    pass
                db.delete(rec)
                cleaned += 1
        if cleaned:
            db.commit()
            print(f"[STARTUP] Cleaned {cleaned} stale file record(s) with missing files")
        elif skip_cleanup:
            print("[STARTUP] Skipped some stale-file checks — storage was unavailable")
        return cleaned
    finally:
        db.close()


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
    _cleanup_stale_files()
    _warm_embeddings_model()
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

    from sqlalchemy.exc import OperationalError, InterfaceError
    from backend.services.file_storage import StorageError

    @app.exception_handler(OperationalError)
    async def db_operational_error_handler(request: Request, exc: OperationalError):
        return JSONResponse(
            status_code=503,
            content={"detail": "Database temporarily unavailable. Please try again in a moment."},
        )

    @app.exception_handler(InterfaceError)
    async def db_interface_error_handler(request: Request, exc: InterfaceError):
        return JSONResponse(
            status_code=503,
            content={"detail": "Database temporarily unavailable. Please try again in a moment."},
        )

    @app.exception_handler(StorageError)
    async def storage_error_handler(request: Request, exc: StorageError):
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc)},
        )

    cors_origin = os.getenv("CORS_ORIGIN", "*")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[cors_origin],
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

    frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")

        _API_PREFIXES = ("api/", "health", "docs", "openapi")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_frontend(full_path: str):
            if any(full_path == p or full_path.startswith(p) for p in _API_PREFIXES):
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            index_path = frontend_dist / "index.html"
            if index_path.exists():
                return FileResponse(str(index_path))
            return JSONResponse({"detail": "Not Found"}, status_code=404)
    else:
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
