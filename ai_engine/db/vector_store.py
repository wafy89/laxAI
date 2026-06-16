"""PGVectorStore configuration for document embeddings (RAG).

Uses Jina Embeddings API (no local model) — zero OOM risk on Render's 512 MB tier.
When using SQLite (local dev fallback), all operations are no-ops.
"""
import os
from typing import Any

from backend.db.engine import engine, SessionLocal, DATABASE_URL

DOCUMENTS_TABLE = "document_embeddings"
EMBEDDING_DIM = 768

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


def get_embeddings_model():
    """Get or create the cached Jina Embeddings API client."""
    global _embeddings_model
    if _embeddings_model is not None:
        return _embeddings_model

    from langchain_community.embeddings import JinaEmbeddings
    _embeddings_model = JinaEmbeddings(
        model="jina-embeddings-v2-base-de",
        jina_api_key=os.environ["JINA_API_KEY"],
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
    """No-op: pgvector persists automatically."""
    pass


def delete_documents_by_file_id(file_id: str) -> int:
    """Delete all document embeddings for a given file_id."""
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
