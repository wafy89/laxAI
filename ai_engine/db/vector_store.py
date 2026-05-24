"""FAISS vector store configuration for document embeddings (RAG)."""
import os

from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings

# FAISS persistence directory
FAISS_INDEX_DIR = os.path.abspath("faiss_index")
os.makedirs(FAISS_INDEX_DIR, exist_ok=True)


def get_embeddings_model():
    """Get Ollama embeddings model (local)."""
    return OllamaEmbeddings(
        model="qwen3-embedding:0.6b",
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    )


def get_vector_store(index_name: str = "default") -> FAISS:
    """
    Load or create a FAISS vector store.

    Args:
        index_name: Name of the index (e.g., 'german_laws', 'uploaded_files')

    Returns:
        FAISS vector store instance
    """
    embeddings = get_embeddings_model()
    index_path = os.path.join(FAISS_INDEX_DIR, index_name)

    # Try to load existing index
    if os.path.exists(index_path):
        return FAISS.load_local(
            index_path, embeddings, allow_dangerous_deserialization=True
        )

    # Use empty text list to create empty index
    vector_store = FAISS.from_texts(
        texts=[""],
        embedding=embeddings,
        metadatas=[{"_init": True}]
    )
    return vector_store


def save_vector_store(vector_store: FAISS, index_name: str):
    """Save FAISS index to disk."""
    index_path = os.path.join(FAISS_INDEX_DIR, index_name)
    vector_store.save_local(index_path)


def save_documents_store(vector_store: FAISS):
    """Save the documents vector store to disk."""
    save_vector_store(vector_store, "documents")


def get_documents_store() -> FAISS:
    """Get the general documents vector store."""
    return get_vector_store(index_name="documents")
