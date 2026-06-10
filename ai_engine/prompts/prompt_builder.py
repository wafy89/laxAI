"""Prompt builder — constructs context messages for LLM calls."""
from typing import Any
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage

from ai_engine.services.prompt_service import get_prompt

def build_system_message(
    followup_to_needed_info: bool = False,
    language: str = "",
) -> SystemMessage:
    """Build base system message from configurable prompt sections."""
    mode = (
        get_prompt("chat_final_answer")
        if followup_to_needed_info
        else get_prompt("chat_clarification")
    )

    lang_section = get_prompt("chat_language").format(
        language=language or "detect automatically"
    )

    sections = [
        get_prompt("chat_priority"),
        get_prompt("chat_role"),
        get_prompt("chat_objective"),
        get_prompt("chat_rules"),
        mode,
        get_prompt("chat_tone"),
        lang_section,
    ]

    sections = [s for s in sections if s]
    return SystemMessage(content="\n\n".join(sections))


def build_summary_message(stored_summary: str) -> SystemMessage | None:
    """Build a dedicated system message for the conversation summary, or None if empty."""
    if not stored_summary:
        return None
    return SystemMessage(content=f"Previous conversation summary: {stored_summary}")


def build_rag_message(documents: list[Any]) -> SystemMessage | None:
    """Build a system message containing retrieved RAG documents, or None if no docs."""
    if not documents:
        return None

    parts = [
        "I have retrieved the following legal documents to help answer the question:"
    ]
    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get("source", "Unknown")
        legal_unit = doc.metadata.get("legal_unit", "N/A")
        unit_num = doc.metadata.get("unit_number", "")
        content = doc.page_content.strip()
        parts.append(
            f"\n--- Document {i} [{legal_unit} {unit_num}] (Source: {source}) ---"
        )
        parts.append(content)

    citation_rules = get_prompt("chat_citation_rules").strip()
    if citation_rules:
        parts.append(f"\n\n{citation_rules}")

    return SystemMessage(content="\n".join(parts))


def build_history_messages(
    messages: list[BaseMessage],
    max_messages: int = 4,
) -> list[BaseMessage]:
    """Return the last N non-system messages, skipping consecutive duplicates.
    Strips citations from additional_kwargs so they are not passed to the LLM."""
    non_system = [m for m in messages if not isinstance(m, SystemMessage)]
    recent = non_system[-max_messages:] if len(non_system) > max_messages else non_system

    result = []
    for msg in recent:
        if result and result[-1].content == msg.content:
            continue
        cleaned = msg.__class__(
            content=msg.content,
            additional_kwargs={k: v for k, v in msg.additional_kwargs.items() if k != "citations"},
        )
        result.append(cleaned)
    return result


def build_user_message(
    prompt: str,
    file_content: str = "",
) -> HumanMessage:
    """Build the user's current question message, optionally with file content."""
    if file_content:
        content = (
            f"[Uploaded File Content]\n{file_content}\n\n"
            f"[User Message]\n{prompt.strip()}"
        )
    else:
        content = prompt.strip()
    return HumanMessage(content=content)

