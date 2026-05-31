import uuid
from datetime import datetime
from typing import Any

from langchain_community.chat_message_histories import SQLChatMessageHistory
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from ai_engine.db.sqlite import engine as _engine


def get_message_history(session_id: str) -> SQLChatMessageHistory:
    """Get or create SQL-backed chat message history for a session"""
    return SQLChatMessageHistory(
        session_id=session_id,
        connection=_engine,
        table_name="chat_history"
    )


_FILE_MARKER = "[Uploaded File Content]\n"
_NEEDS_INFO_MARKER = "[NEEDS_INFO]"


def _clean_for_display(content: str) -> str:
    """Strip raw file content and [NEEDS_INFO] JSON from history display."""
    if content.strip().startswith(_NEEDS_INFO_MARKER):
        return "The system needs more information to provide an accurate response."
    if content.startswith(_FILE_MARKER):
        parts = content.split("\n\n[User Message]\n", 1)
        if len(parts) == 2:
            return f"[File attached] {parts[1]}"
    return content


def _extract_file_content(raw: str) -> str | None:
    """Extract file content from a raw user message, or None if no file."""
    if not raw.startswith(_FILE_MARKER):
        return None
    # Strip the marker prefix
    rest = raw[len(_FILE_MARKER):]
    parts = rest.split("\n\n[User Message]\n", 1)
    if len(parts) == 2:
        return parts[0]
    return None


def _extract_citations(msg: Any) -> list[dict]:
    """Extract citations from additional_kwargs if present."""
    if not isinstance(msg, AIMessage):
        return []
    raw = msg.additional_kwargs.get("citations", [])
    if isinstance(raw, list):
        return raw
    return []


def convert_to_schema_message(msg, user_id: str) -> dict:
    """Convert LangChain message to dict (for API serialization)"""
    role = "unknown"
    if isinstance(msg, HumanMessage):
        role = "user"
    elif isinstance(msg, AIMessage):
        role = "assistant"
    elif isinstance(msg, SystemMessage):
        role = "system"

    citations_data = _extract_citations(msg)
    file_content = _extract_file_content(msg.content)
    display_content = _clean_for_display(msg.content)

    if file_content:
        has_file_attachment = True
        content = f"{file_content}\n\n{display_content}"
    else:
        has_file_attachment = False
        content = display_content

    return {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "role": role,
        "content": content,
        "file_content": file_content,
        "has_file_attachment": has_file_attachment,
        "citations": citations_data,
        "created_at": datetime.utcnow(),
    }


def add_user_message_deduplicated(
    message_history: SQLChatMessageHistory, content: str
) -> None:
    """Add user message, skipping if identical to the last message."""
    messages = message_history.messages
    if messages and isinstance(messages[-1], HumanMessage) and messages[-1].content == content:
        return
    message_history.add_user_message(content)


def add_ai_message_deduplicated(
    message_history: SQLChatMessageHistory, content: str
) -> None:
    """Add AI message, skipping if identical to the last message."""
    messages = message_history.messages
    if messages and isinstance(messages[-1], AIMessage) and messages[-1].content == content:
        return
    message_history.add_ai_message(content)


def add_ai_message_with_citations(
    message_history: SQLChatMessageHistory, content: str, citations: list[dict]
) -> None:
    """Add AI message with citations stored in additional_kwargs."""
    messages = message_history.messages
    if messages and isinstance(messages[-1], AIMessage) and messages[-1].content == content:
        return
    msg = AIMessage(content=content, additional_kwargs={"citations": citations})
    message_history.add_message(msg)


def get_user_chat_history(session_id: str, user_id: str) -> list[dict]:
    """Get chat history for a session as dicts"""
    message_history = get_message_history(session_id)

    return [
        convert_to_schema_message(msg, user_id)
        for msg in message_history.messages
    ]
