"""PGVectorStore configuration for document embeddings (RAG).

Replaces the old FAISS implementation. Vectors persist automatically
in PostgreSQL via the langchain-postgres PGVector.
When using SQLite (local dev fallback), all operations are no-ops.
"""
import os
from pathlib import Path
from typing import Any

from backend.db.engine import engine, SessionLocal, DATABASE_URL

DOCUMENTS_TABLE = "document_embeddings"
EMBEDDING_DIM = 384

_IS_SQLITE = str(engine.url).startswith("sqlite")
_pg_vector_store = None
_embeddings_model = None


class _NoopVectorStore:
    """Stand-in for SQLite mode — silently discards all operations."""

    def similarity_search(self, query: str, k: int = 4, **kwargs) -> list[Any]:
        return []

    def add_documents(self, documents: list[Any], **kwargs) -> list[str]:
        return [f"noop-{i}" for i in range(len(documents))]

    async def aadd_documents(self, documents: list[Any], **kwargs) -> list[str]:
        return self.add_documents(documents, **kwargs)


def _get_cache_dir() -> str:
    """Resolve the FastEmbed model cache directory.

    Uses FASTEMBED_CACHE_DIR env var if set, otherwise defaults to
    .fastembed_cache/ in the project root.  On Render, /tmp is ephemeral
    so we avoid it — the project directory persists for the lifetime
    of the service instance.
    """
    env_dir = os.getenv("FASTEMBED_CACHE_DIR")
    if env_dir:
        return env_dir

    project_root = Path(__file__).resolve().parent.parent.parent
    cache_dir = project_root / ".fastembed_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return str(cache_dir)


def get_embeddings_model():
    """Get or create the cached FastEmbed embeddings model.

    Threads & max_length are kept low to stay within Render's 512 MB limit.
    The model is loaded once and reused across all calls to avoid
    loading multiple copies into memory.
    """
    global _embeddings_model
    if _embeddings_model is not None:
        return _embeddings_model

    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"

    from langchain_community.embeddings import FastEmbedEmbeddings
    _embeddings_model = FastEmbedEmbeddings(
        model_name="BAAI/bge-small-en-v1.5",
        cache_dir=_get_cache_dir(),
        threads=1,
        max_length=256,
        providers=["CPUExecutionProvider"],
    )
    return _embeddings_model


def get_vector_store():
    """Get or create the PGVectorStore for document embeddings.
    Returns a no-op store when using SQLite (local dev)."""
    if _IS_SQLITE:
        return _NoopVectorStore()
    return _get_pg_vector_store()


def get_documents_store():
    """Get the general documents vector store (alias for get_vector_store)."""
    return get_vector_store()


def save_documents_store(_vector_store=None):
    """No-op: pgvector persists automatically.
    Kept for backward compatibility with callers."""
    pass


def delete_documents_by_file_id(file_id: str) -> int:
    """Delete all document embeddings for a given file_id.
    Returns the number of rows deleted."""
    if _IS_SQLITE:
        return 0
    from sqlalchemy import text
    with SessionLocal() as db:
        result = db.execute(
            text("DELETE FROM langchain_pg_embedding WHERE cmetadata->>'file_id' = :file_id"),
            {"file_id": file_id},
        )
        db.commit()
        return result.rowcount


def _get_pg_vector_store():
    """Create or return cached PGVector store (PostgreSQL only)."""
    global _pg_vector_store
    if _pg_vector_store is not None:
        return _pg_vector_store

    from langchain_postgres import PGVector

    embeddings = get_embeddings_model()
    _pg_vector_store = PGVector(
        embeddings=embeddings,
        connection=DATABASE_URL,
        collection_name=DOCUMENTS_TABLE,
        use_jsonb=True,
    )
    return _pg_vector_store
