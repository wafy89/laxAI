"""Vector store configuration for document embeddings (RAG).

Production: PGVectorStore with Jina Embeddings API
Local: FAISS with Jina Embeddings API

Environment detection via ENVIRONMENT variable:
- production: Uses PGVector (PostgreSQL)
- development (default): Uses FAISS (local disk)
"""
import os
from typing import Any

from backend.db.engine import engine, SessionLocal, DATABASE_URL

DOCUMENTS_TABLE = "document_embeddings"
EMBEDDING_DIM = 768

_IS_PRODUCTION = os.getenv("ENVIRONMENT", "development") == "production"
_pg_vector_store = None
_faiss_vector_store = None
_embeddings_model = None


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
    """Get or create the appropriate vector store based on environment.

    Production: PGVector (PostgreSQL)
    Development: FAISS (local disk)
    """
    if _IS_PRODUCTION:
        return _get_pg_vector_store()
    return _get_faiss_vector_store()


def get_documents_store():
    """Get the general documents vector store (alias for get_vector_store)."""
    return get_vector_store()


def save_documents_store(vector_store=None):
    """Persist vector store to disk.

    Production: pgvector persists automatically
    Development: FAISS saves to disk after each add_documents call
    """
    if not _IS_PRODUCTION and vector_store is not None:
        print("[VECTOR] Saving FAISS index to disk", flush=True)
        index_path = os.path.join(os.path.abspath("faiss_index"), "documents")
        vector_store.save_local(index_path)


def delete_documents_by_file_id(file_id: str) -> int:
    """Delete all document embeddings for a given file_id.

    Production: Deletes rows from langchain_pg_embedding table
    Development: Marks documents as deleted in FAISS metadata
    """
    if _IS_PRODUCTION:
        from sqlalchemy import text
        with SessionLocal() as db:
            result = db.execute(
                text("DELETE FROM langchain_pg_embedding WHERE cmetadata->>'file_id' = :file_id"),
                {"file_id": file_id},
            )
            db.commit()
            return result.rowcount

    # FAISS: Mark as deleted in metadata
    store = get_vector_store()
    deleted_count = 0

    for doc_id, doc in store.docstore._dict.items():
        if doc.metadata.get("file_id") == file_id:
            doc.metadata["_deleted"] = True
            deleted_count += 1

    if deleted_count > 0:
        print(f"[VECTOR] Marked {deleted_count} documents as deleted for file_id={file_id}", flush=True)
        index_path = os.path.join(os.path.abspath("faiss_index"), "documents")
        store.save_local(index_path)

    return deleted_count


def _get_pg_vector_store():
    """Create or return cached PGVector store (production only)."""
    global _pg_vector_store
    if _pg_vector_store is not None:
        return _pg_vector_store

    from langchain_postgres import PGVector

    print("[VECTOR] Initializing PGVector store", flush=True)
    embeddings = get_embeddings_model()
    _pg_vector_store = PGVector(
        embeddings=embeddings,
        connection=DATABASE_URL,
        collection_name=DOCUMENTS_TABLE,
        use_jsonb=True,
    )
    return _pg_vector_store


def _get_faiss_vector_store():
    """Create or return cached FAISS vector store (development only)."""
    global _faiss_vector_store
    if _faiss_vector_store is not None:
        return _faiss_vector_store

    from langchain_community.vectorstores import FAISS

    index_dir = os.path.abspath("faiss_index")
    os.makedirs(index_dir, exist_ok=True)
    index_path = os.path.join(index_dir, "documents")
    embeddings = get_embeddings_model()

    if os.path.exists(os.path.join(index_path, "index.faiss")):
        print("[VECTOR] Loading existing FAISS index", flush=True)
        _faiss_vector_store = FAISS.load_local(
            index_path,
            embeddings,
            allow_dangerous_deserialization=True
        )
    else:
        print("[VECTOR] Creating new FAISS index", flush=True)
        _faiss_vector_store = FAISS.from_texts(
            texts=[""],
            embedding=embeddings,
            metadatas=[{"_init": True}]
        )

    return _faiss_vector_store
