"""PGVectorStore configuration for document embeddings (RAG).

Replaces the old FAISS implementation. Vectors persist automatically
in PostgreSQL via the langchain-postgres PGVectorStore.
"""
import os

from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVectorStore
from langchain_postgres.engine import PGEngine

from backend.db.engine import engine, SessionLocal

DOCUMENTS_TABLE = "document_embeddings"


def get_embeddings_model():
    """Get Ollama embeddings model (local)."""
    return OllamaEmbeddings(
        model="bge-m3",
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    )


def get_vector_store() -> PGVectorStore:
    """Get or create the PGVectorStore for document embeddings."""
    embeddings = get_embeddings_model()
    pg_engine = PGEngine.from_connection_string(
        url=str(engine.url),
    )
    vector_store = PGVectorStore.create(
        embeddings=embeddings,
        table_name=DOCUMENTS_TABLE,
        engine=pg_engine,
        vector_size=1024,
    )
    return vector_store


def get_documents_store() -> PGVectorStore:
    """Get the general documents vector store (alias for get_vector_store)."""
    return get_vector_store()


def save_documents_store(_vector_store=None):
    """No-op: pgvector persists automatically.
    Kept for backward compatibility with callers."""
    pass


def delete_documents_by_file_id(file_id: str) -> int:
    """Delete all document embeddings for a given file_id.
    Returns the number of rows deleted."""
    from sqlalchemy import text
    with SessionLocal() as db:
        result = db.execute(
            text("DELETE FROM document_embeddings WHERE file_id = :file_id"),
            {"file_id": file_id},
        )
        db.commit()
        return result.rowcount
