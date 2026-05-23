"""Prompt builder — constructs context messages for LLM calls."""
from typing import Any
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage


CURRENT_QUESTION_PRIORITY_INSTRUCTION = (
    "Priority instruction: Your primary focus is the user's most recent question at "
    "the end of the conversation. Use conversation history, summaries, and legal "
    "documents only as supporting context. Do not let historical context override or "
    "distract from answering the user's latest query."
)

NEEDS_INFO_FORMAT_INSTRUCTION = (
    "If the user's situation lacks necessary information for a complete answer, "
    "you MUST use ONLY this format \u2014 do NOT answer the question, do NOT give partial advice:\n"
    "\n"
    "[NEEDS_INFO]\n"
    '["<question 1>", "<question 2>", "..."]\n'
    "\n"
    "Rules:\n"
    "- NEVER provide any answer or advice when information is missing. "
    "Output ONLY [NEEDS_INFO] + the JSON list.\n"
    "- Return only [NEEDS_INFO] and one valid JSON list of all missing-info questions.\n"
    "- No introductions, no explanations, no final answer, no labels, no partial advice.\n"
    "- Each list item must be one direct question.\n"
    "- Keep each item short and specific.\n"
    "- Use the same language as the user for list items.\n"
    "- Include every required question in this single list (no staged batches).\n"
    "- Do not ask generic requirement-check questions.\n"
    "- Ask for concrete, verifiable inputs: exact level/value/date/status/document.\n"
    "- Prefer options or formats when relevant "
    "(examples: A1/A2/B1/B2/C1/C2, YYYY-MM-DD).\n"
    "\n"
    "Example (EN):\n"
    "User: I have a problem with my landlord.\n"
    "Assistant:\n"
    "[NEEDS_INFO]\n"
    '["Which country or state applies to your case?", '
    '"What happened exactly, and when?", '
    '"Do you have a written lease agreement?"]\n'
    "\n"
    "Example (AR):\n"
    "User: \u0639\u0646\u062f\u064a \u0645\u0634\u0643\u0644\u0629 "
    "\u0642\u0627\u0646\u0648\u0646\u064a\u0629 \u0645\u0639 "
    "\u0635\u0627\u062d\u0628 \u0627\u0644\u0628\u064a\u062a.\n"
    "Assistant:\n"
    "[NEEDS_INFO]\n"
    '["\u0641\u064a \u0623\u064a \u062f\u0648\u0644\u0629 \u0623\u0648 '
    '\u0648\u0644\u0627\u064a\u0629 \u062a\u0642\u0639 \u0627\u0644\u0642\u0636\u064a\u0629?", '
    '"\u0645\u0627 \u0627\u0644\u0630\u064a \u062d\u062f\u062b '
    '\u0628\u0627\u0644\u0636\u0628\u0637 \u0648\u0645\u062a\u0649?", '
    '"\u0647\u0644 \u064a\u0648\u062c\u062f \u0639\u0642\u062f '
    '\u0625\u064a\u062c\u0627\u0631 \u0645\u0643\u062a\u0648\u0628?"]\n'
    "\n"
    "Bad vs Good (EN):\n"
    'Bad: "You can apply for citizenship but first tell me your language level." '
    "(wrong \u2014 gave advice AND asked)\n"
    "Good: [NEEDS_INFO] with only the questions (correct \u2014 no advice)\n"
    'Bad: "Do you meet the language requirements for citizenship?"\n'
    'Good: "What is your certified German language level '
    "(A1, A2, B1, B2, C1, or C2)?"
)

FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION = (
    "The user is answering previously requested details. You MUST provide the best "
    "possible final answer now. Do NOT ask any follow-up questions. Do NOT use "
    "[NEEDS_INFO]. If any detail is still missing, make reasonable assumptions and "
    "answer based on what you have. Never request additional information at this stage."
)


_SYSTEM_TEMPLATE = (
    "{priority}\n"
    "You are a legal assistant AI. "
    "{role_detail}"
    "If the question lacks sufficient detail or context to provide an "
    "accurate legal answer, ask for the missing details first.\n"
    "{mode}"
)


def detect_language(text: str) -> str:
    """Detect if text contains Arabic script. Returns 'Arabic' or 'English'."""
    if not text:
        return "English"
    arabic_count = sum(1 for c in text if '\u0600' <= c <= '\u06FF' or '\u0750' <= c <= '\u077F' or '\u08A0' <= c <= '\u08FF')
    return "Arabic" if arabic_count > len(text) * 0.1 else "English"


def build_system_message(
    followup_to_needed_info: bool = False,
    stored_summary: str = "",
    user_prompt: str = "",
) -> SystemMessage:
    """Build base system message with role, behavior, and mode instruction."""
    mode_instruction = (
        FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION
        if followup_to_needed_info
        else NEEDS_INFO_FORMAT_INSTRUCTION
    )

    language = detect_language(user_prompt or stored_summary)

    if stored_summary:
        role_detail = (
            f"Respond in {language}, "
            "unless the user explicitly requests a specific language. "
            f"Previous conversation context: {stored_summary} "
        )
    else:
        role_detail = (
            "Provide accurate, concise legal information. "
            f"Respond in {language}, "
            "unless the user explicitly requests a specific language. "
        )

    content = _SYSTEM_TEMPLATE.format(
        priority=CURRENT_QUESTION_PRIORITY_INSTRUCTION,
        role_detail=role_detail,
        mode=mode_instruction,
    )
    return SystemMessage(content=content)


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

    parts.append(
        "\n\nIf the provided legal text doesn't contain the answer, say so clearly.\n"
        "If you used information from the legal documents above in your answer, "
        "you MUST end your response with the token [USED_RAG_CONTEXT]."
    )

    return SystemMessage(content="\n".join(parts))


def build_history_messages(
    messages: list[BaseMessage],
    max_messages: int = 4,
) -> list[BaseMessage]:
    """Return the last N non-system messages, skipping consecutive duplicates."""
    non_system = [m for m in messages if not isinstance(m, SystemMessage)]
    recent = non_system[-max_messages:] if len(non_system) > max_messages else non_system

    result = []
    for msg in recent:
        if result and result[-1].content == msg.content:
            continue
        result.append(msg)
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
