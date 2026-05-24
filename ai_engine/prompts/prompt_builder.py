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

_LANGUAGE_MATCH_INSTRUCTION = (
    "IMPORTANT LANGUAGE RULE: You MUST output your response "
    "in the EXACT SAME LANGUAGE as the user's message below. "
    "Detect the user's language from their message and respond entirely in that language."
)

INTAKE_GATE_PROMPT = (
    f"{_LANGUAGE_MATCH_INSTRUCTION}\n\n"
    "You are a legal intake gate.\n"
    "Decide whether the assistant must ask for additional user details before giving an accurate answer.\n\n"
    "Return JSON fields:\n"
    "- needs_more_info: true/false\n"
    "- needed_info: list of all missing questions\n\n"
    "Rules:\n"
    "- If the user asks a personal eligibility/action question (e.g., 'can I apply', 'am I eligible', "
    "'what should I do in my case'), and key facts are missing, set needs_more_info=true.\n"
    "- If the user asks only general legal information, set needs_more_info=false.\n"
    "- Use known facts from stored summary; do not ask questions already answered there.\n"
    "- needed_info must be concrete and measurable (exact status, dates, levels, documents).\n"
    "- Do not use generic requirement-check phrasing.\n"
    "- Return the complete list in one response (no staged batches).\n"
    "- If needs_more_info=false, return needed_info=[]."
)

NORMALIZE_CONTRACT_PROMPT = (
    "You are a strict response normalizer.\n"
    "Task: detect whether the assistant response is asking the user for more information.\n"
    "Return JSON fields:\n"
    "- needs_more_info: true/false\n"
    "- needed_info: list of direct needed questions only\n\n"
    "Rules:\n"
    "- If assistant is requesting any additional user data (even after giving partial advice), needs_more_info=true.\n"
    "- If the assistant gave a partial answer AND asked follow-up questions, needs_more_info is still true — extract the questions.\n"
    "- needed_info must contain only explicit questions present in the assistant response.\n"
    "- No paraphrase, no intro text, no explanations.\n"
    "- If not requesting more info, return needs_more_info=false and needed_info=[]."
)

REFINE_QUESTIONS_PROMPT = (
    f"{_LANGUAGE_MATCH_INSTRUCTION}\n\n"
    "You refine clarifying questions.\n"
    "Input is a list of needed-info questions.\n"
    "Rewrite each question to be concrete and measurable while keeping same meaning.\n\n"
    "Rules:\n"
    "- Keep only a JSON list in field `needed_info`.\n"
    "- No intro text, no explanations.\n"
    "- Keep the same language as the user prompt.\n"
    "- Avoid generic requirement checks such as 'Do you meet requirements?'.\n"
    "- Ask for exact values, levels, dates, statuses, or documents.\n"
    "- Keep one question per missing fact.\n"
    "- If a question is already specific, keep it as-is."
)

TRANSLATE_TO_GERMAN_PROMPT = (
    "Translate the following user query to German. "
    "If the query is already in German, return it verbatim. "
    "Output ONLY the translated text, no explanations, no quotes."
)


def build_system_message(
    followup_to_needed_info: bool = False,
    language: str = "",
) -> SystemMessage:
    """Build base system message with role, behavior, and mode instruction."""
    mode_instruction = (
        FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION
        if followup_to_needed_info
        else NEEDS_INFO_FORMAT_INSTRUCTION
    )

    role_detail = (
        "Provide accurate, concise legal information. "
        f"Respond in the same language as the user's message ({language or 'detect automatically'}), "
        "unless the user explicitly requests a specific language. "
    )

    content = _SYSTEM_TEMPLATE.format(
        priority=CURRENT_QUESTION_PRIORITY_INSTRUCTION,
        role_detail=role_detail,
        mode=mode_instruction,
    )
    return SystemMessage(content=content)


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


def build_intake_gate_context(
    user_prompt: str,
    stored_summary: str,
) -> list[SystemMessage]:
    """Build context messages for the precheck intake gate."""
    return [
        SystemMessage(content=INTAKE_GATE_PROMPT),
        SystemMessage(content=f"Stored summary:\n{stored_summary or 'None'}\n\nUser prompt:\n{user_prompt}"),
    ]


def build_normalize_context(
    user_prompt: str,
    assistant_response: str,
) -> list[SystemMessage]:
    """Build context messages for response contract normalization."""
    return [
        SystemMessage(content=NORMALIZE_CONTRACT_PROMPT),
        SystemMessage(content=f"User prompt:\n{user_prompt}\n\nAssistant response:\n{assistant_response}"),
    ]


def build_refine_context(
    user_prompt: str,
    needed_info: list[str],
) -> list[SystemMessage]:
    """Build context messages for refining needed-info questions."""
    import json
    return [
        SystemMessage(content=REFINE_QUESTIONS_PROMPT),
        SystemMessage(content=f"User prompt:\n{user_prompt}\n\nNeeded questions:\n{json.dumps(needed_info, ensure_ascii=False)}"),
    ]


def build_translate_context(text: str) -> list[SystemMessage]:
    """Build context messages for translating a query to German."""
    return [
        SystemMessage(content=TRANSLATE_TO_GERMAN_PROMPT),
        SystemMessage(content=f"Query:\n{text}"),
    ]
