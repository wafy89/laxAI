"""Shared Langfuse tracing helpers for legacy and agentic chat flows."""
import os
from typing import Any

try:
    from langfuse import Langfuse, propagate_attributes
    from langfuse.langchain import CallbackHandler
except Exception:  # pragma: no cover - optional dependency
    Langfuse = None  # type: ignore[assignment]
    propagate_attributes = None  # type: ignore[assignment]
    CallbackHandler = None  # type: ignore[assignment]


def _is_langfuse_configured() -> bool:
    return bool(
        os.getenv("LANGFUSE_PUBLIC_KEY")
        and os.getenv("LANGFUSE_SECRET_KEY")
    )


def get_langfuse_client():
    """Get the Langfuse client instance."""
    if Langfuse is None or not _is_langfuse_configured():
        return None
    return Langfuse(
        secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
        public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
        host=os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
    )


def build_langfuse_runnable_config(
        *,
        mode: str,
        user_id: str,
        endpoint: str
) -> dict[str, Any] | None:
    """
    Build a RunnableConfig dictionary for LangChain invokes.
    Returns None when Langfuse is not installed or not configured.
    """
    if CallbackHandler is None:
        return None
    if not _is_langfuse_configured():
        return None

    try:
        handler = CallbackHandler()
    except Exception:
        return None

    tags = [f"mode:{mode}", f"endpoint:{endpoint}", "service:chat"]
    metadata = {
        "langfuse_user_id": user_id,
        "langfuse_session_id": f"{mode}:{user_id}",
        "langfuse_tags": tags,
        "chat_mode": mode,
        "chat_endpoint": endpoint,
    }
    return {
        "callbacks": [handler],
        "run_name": f"chat_{mode}",
        "tags": tags,
        "metadata": metadata,
    }


def create_chat_trace(
    mode: str,
    user_id: str,
    endpoint: str,
    prompt: str,
    file_context: str = ""
):
    """
    Create a Langfuse trace for chat operations using context manager.
    Returns a context manager for tracing the chat operation.
    """
    client = get_langfuse_client()
    if client is None:
        return None

    return client.start_as_current_observation(
        as_type="span",
        name=f"chat_{mode}",
        input={
            "user_prompt": prompt,
            "file_context": file_context,
            "mode": mode,
            "endpoint": endpoint
        },
        metadata={
            "user_id": user_id,
            "session_id": f"{mode}:{user_id}",
            "tags": [f"mode:{mode}", f"endpoint:{endpoint}", "service:chat"]
        }
    )


def create_rag_trace(query: str, k: int = 3):
    """
    Create a Langfuse trace for RAG retrieval operations.
    Returns a context manager for tracing the RAG operation.
    """
    client = get_langfuse_client()
    if client is None:
        return None

    return client.start_as_current_observation(
        as_type="span",
        name="rag_retrieval",
        input={
            "query": query,
            "k": k
        },
        metadata={
            "service": "rag",
            "operation": "vector_search"
        }
    )
