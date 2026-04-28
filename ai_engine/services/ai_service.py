"""AI Chat service with intelligent context management via summarization."""
import os
from typing import Any

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI

from ai_engine.services.chat_history_service import get_message_history
from ai_engine.services.summarization_service import (
    generate_summary,
    get_or_create_summary,
    update_summary,
    get_stored_summary
)
from ai_engine.services.token_counter import (
    should_summarize,
    split_messages_for_summarization
)

# Main LLM for responses
llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.7,
    api_key=os.getenv("OPENAI_API_KEY")
)

# Constants
MAX_RECENT_MESSAGES = 4  # Keep last N messages verbatim
MAX_CITATION_CHARS = 1700


async def build_context_messages(user_id: str) -> list:
    """
    Build optimized context for LLM:
    - Use stored summary for old context (cheap) - optional
    - Keep recent messages verbatim (accurate)
    Returns: List of non-system messages only (system message added separately)
    """
    message_history = get_message_history(user_id)
    all_messages = message_history.messages

    if not all_messages:
        return []

    # Check if we need to summarize
    if should_summarize(all_messages):
        # Split: old messages to summarize, recent to keep
        to_summarize, to_keep = split_messages_for_summarization(
            all_messages,
            keep_recent=MAX_RECENT_MESSAGES
        )

        # Get existing summary
        stored_summary = get_stored_summary(user_id)

        # If there are new messages to summarize, update the summary
        if to_summarize:
            # Combine old summary with new messages
            context_to_summarize = []
            if stored_summary:
                context_to_summarize.append(
                    SystemMessage(content=f"Previous context: {stored_summary}")
                )
            context_to_summarize.extend(to_summarize)

            # Generate new summary (one-time cost)
            new_summary = await generate_summary(context_to_summarize)

            # Get last message ID for tracking
            last_msg_id = to_summarize[-1].id if hasattr(to_summarize[-1], 'id') else None

            # Save to database for future reuse
            update_summary(user_id, new_summary, str(last_msg_id))

        # Build final context: return recent messages only (no system message here)
        recent_messages = [m for m in to_keep if not isinstance(m, SystemMessage)]
        return recent_messages
    else:
        # Under token limit, use all messages as-is (skip system messages)
        return [m for m in all_messages if not isinstance(m, SystemMessage)]


async def process_chat(user_id: str, prompt: str) -> dict[str, Any]:
    """
    Process chat with smart context management:
    1. Full history saved to SQL (for display)
    2. Summarized context sent to LLM (for cost savings)
    3. RAG context retrieved and injected for legal questions
    """
    # Get message history
    message_history = get_message_history(user_id)

    # Initialize summary record if needed
    get_or_create_summary(user_id)

    # Add user message to history (permanent storage)
    message_history.add_user_message(prompt.strip())

    # Retrieve relevant documents from vector store (RAG)
    retrieved_docs: list[Any] = []
    try:
        retrieved_docs = retrieve_context_docs(prompt.strip(), k=3)
    except Exception as rag_error:
        print(f"RAG retrieval error (non-blocking): {rag_error}")
    citations = build_citations(retrieved_docs)

    # Build optimized context (chat history only, no system message)
    context_messages = await build_context_messages(user_id)

    # Get stored summary for conversation context
    stored_summary = get_stored_summary(user_id)

    # Add ONE system message based on context
    if retrieved_docs:
        # RAG context takes priority for legal questions
        rag_prompt = build_rag_system_prompt(retrieved_docs)
        context_messages.insert(0, SystemMessage(content=rag_prompt))
    elif stored_summary:
        # Include conversation summary if available
        context_messages.insert(0, SystemMessage(
            content=f"You are a legal assistant AI. Respond in the same language as the user's message, unless the user explicitly requests a specific language. Previous conversation context: {stored_summary}"
        ))
    else:
        # Generic system message for new conversations
        context_messages.insert(0, SystemMessage(
            content="You are a legal assistant AI. Provide accurate, concise legal information. Respond in the same language as the user's message, unless the user explicitly requests a specific language."))

    # Get AI response with optimized context
    response = llm.invoke(context_messages)
    response_text = response.content

    # Save AI response to history (permanent storage)
    message_history.add_ai_message(response_text)

    return {
        "answer": response_text,
        "citations": citations
    }


def is_ai_configured() -> bool:
    """Check if AI service is properly configured"""
    return bool(os.getenv("OPENAI_API_KEY"))


def build_rag_system_prompt(documents: list) -> str:
    """Format retrieved documents into RAG system prompt."""
    context_parts = [
        "You are a legal assistant AI with access to legal documents. Respond in the same language as the user's message, unless the user explicitly requests a specific language. Use the following relevant legal text to answer the user's question:"]

    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get('source', 'Unknown')
        legal_unit = doc.metadata.get('legal_unit', 'N/A')
        unit_num = doc.metadata.get('unit_number', '')
        content = doc.page_content.strip()

        context_parts.append(f"\n--- Document {i} [{legal_unit} {unit_num}] (Source: {source}) ---")
        context_parts.append(content)

    context_parts.append("\nIf the provided legal text doesn't contain the answer, say so clearly.")
    return "\n".join(context_parts)


def retrieve_context_docs(prompt: str, k: int = 3) -> list[Any]:
    """Retrieve context chunks from vector store."""
    from ai_engine.db.vector_store import get_documents_store

    vector_store = get_documents_store()
    docs = vector_store.similarity_search(prompt, k=k)
    return [doc for doc in docs if not doc.metadata.get("_init")]


def build_citations(retrieved_docs: list[Any]) -> list[dict[str, Any]]:
    """Build API-safe citation objects from retrieved documents."""
    citations: list[dict[str, Any]] = []
    for doc in retrieved_docs:
        chunk_text = doc.page_content.strip()
        if len(chunk_text) > MAX_CITATION_CHARS:
            chunk_text = f"{chunk_text[:MAX_CITATION_CHARS].rstrip()}..."

        citations.append({
            "source_file": str(doc.metadata.get("source", "Unknown")),
            "legal_unit": doc.metadata.get("legal_unit"),
            "chunk_text": chunk_text
        })
    return citations
