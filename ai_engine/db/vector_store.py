"""PGVectorStore configuration for document embeddings (RAG).

Replaces the old FAISS implementation. Vectors persist automatically
in PostgreSQL via the langchain-postgres PGVectorStore.
When using SQLite (local dev fallback), all operations are no-ops.
"""
from typing import Any

from langchain_community.embeddings import FastEmbedEmbeddings

from backend.db.engine import engine, SessionLocal, DATABASE_URL

DOCUMENTS_TABLE = "document_embeddings"
EMBEDDING_DIM = 384

_IS_SQLITE = str(engine.url).startswith("sqlite")
_pg_vector_store = None


class _NoopVectorStore:
    """Stand-in for SQLite mode — silently discards all operations."""

    def similarity_search(self, query: str, k: int = 4, **kwargs) -> list[Any]:
        return []

    def add_documents(self, documents: list[Any], **kwargs) -> list[str]:
        return [f"noop-{i}" for i in range(len(documents))]

    async def aadd_documents(self, documents: list[Any], **kwargs) -> list[str]:
        return self.add_documents(documents, **kwargs)


def get_embeddings_model():
    """Get FastEmbed embeddings model (lightweight, no torch, supports German)."""
    return FastEmbedEmbeddings(
        model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    )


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
            text("DELETE FROM document_embeddings WHERE file_id = :file_id"),
            {"file_id": file_id},
        )
        db.commit()
        return result.rowcount


def _get_pg_vector_store():
    """Create or return cached PGVectorStore (PostgreSQL only)."""
    global _pg_vector_store
    if _pg_vector_store is not None:
        return _pg_vector_store

    from langchain_postgres import PGVectorStore
    from langchain_postgres.v2.engine import PGEngine

    embeddings = get_embeddings_model()
    pg_engine = PGEngine.from_connection_string(
        url=str(engine.url),
    )
    _pg_vector_store = PGVectorStore.create(
        embeddings=embeddings,
        table_name=DOCUMENTS_TABLE,
        engine=pg_engine,
        vector_size=EMBEDDING_DIM,
    )
    return _pg_vector_store
