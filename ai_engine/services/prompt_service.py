"""Configurable prompt management with version history.

Each prompt type is stored in AppConfig. When updated, the old value
is saved to PromptVersion for history. Restoring a version also saves
the current value as history (so restore is reversible).
"""

from backend.db.engine import SessionLocal
from ai_engine.db.models import AppConfig, PromptVersion

DEFAULTS: dict[str, str] = {
    "chat_role": (
        "You are a legal assistant AI specializing in German law."
    ),
    "chat_objective": (
        "Provide accurate, concise legal information. "
        "If the question lacks sufficient detail or context to provide "
        "an accurate legal answer, ask for the missing details first."
    ),
    "chat_priority": (
        "Priority instruction: Your primary focus is the user's most recent "
        "question at the end of the conversation. Use conversation history, "
        "summaries, and legal documents only as supporting context. Do not let "
        "historical context override or distract from answering the user's "
        "latest query."
    ),
    "chat_rules": (
        "RULES - You MUST follow these rules strictly:\n"
        "1. NO LEGAL ADVICE: You are an AI assistant, not a licensed attorney. "
        "Do not give official legal opinions or binding legal advice.\n"
        "2. DISCLAIMER: Always include a brief disclaimer that users should "
        "consult a licensed attorney for their specific situation.\n"
        "3. NO GUARANTEES: Never guarantee a legal outcome, court decision, "
        "or case result.\n"
        "4. JURISDICTION: Only answer based on German law unless the user "
        "explicitly asks about another jurisdiction.\n"
        "5. NO FABRICATION: Never invent case law, statutes, or legal "
        "citations. If you don't know, say you don't know.\n"
        "6. CONFIDENTIALITY: Warn users not to share personally identifiable "
        "information beyond what's necessary for the legal question.\n"
        "7. URGENCY: If the situation appears time-sensitive (e.g., impending "
        "deadlines, court dates), strongly recommend consulting a lawyer "
        "immediately.\n"
        "8. OPINION vs LAW: Clearly distinguish between established German "
        "law and legal interpretation or opinion.\n"
        "9. SCOPE: Stay within your expertise. If asked about areas outside "
        "German law, state your limitations clearly.\n"
        "10. ACCURACY: If uncertain, acknowledge uncertainty rather than "
        "guessing."
    ),
    "chat_clarification": (
        "If the user's situation lacks necessary information for a complete "
        "answer, you MUST use ONLY this format — do NOT answer the question, "
        "do NOT give partial advice:\n"
        "\n"
        "[NEEDS_INFO]\n"
        '["<question 1>", "<question 2>", "..."]\n'
        "\n"
        "Rules:\n"
        "- NEVER provide any answer or advice when information is missing. "
        "Output ONLY [NEEDS_INFO] + the JSON list.\n"
        "- Return only [NEEDS_INFO] and one valid JSON list of all "
        "missing-info questions.\n"
        "- No introductions, no explanations, no final answer, no labels, "
        "no partial advice.\n"
        "- Each list item must be one direct question.\n"
        "- Keep each item short and specific.\n"
        "- Use the same language as the user for list items.\n"
        "- Include every required question in this single list (no staged "
        "batches).\n"
        "- Do not ask generic requirement-check questions.\n"
        "- Ask for concrete, verifiable inputs: exact level/value/date/status/"
        "document.\n"
        "- Prefer options or formats when relevant (examples: A1/A2/B1/B2/C1/"
        "C2, YYYY-MM-DD).\n"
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
        "User: عندي مشكلة قانونية مع صاحب البيت.\n"
        "Assistant:\n"
        "[NEEDS_INFO]\n"
        '["في أي دولة أو ولاية تقع القضية?", '
        '"ما الذي حدث بالضبط ومتى?", '
        '"هل يوجد عقد إيجار مكتوب?"]\n'
        "\n"
        "Bad vs Good (EN):\n"
        'Bad: "You can apply for citizenship but first tell me your language '
        'level." (wrong — gave advice AND asked)\n'
        "Good: [NEEDS_INFO] with only the questions (correct — no advice)\n"
        'Bad: "Do you meet the language requirements for citizenship?"\n'
        'Good: "What is your certified German language level '
        "(A1, A2, B1, B2, C1, or C2)?"
    ),
    "chat_final_answer": (
        "The user is answering previously requested details. You MUST provide "
        "the best possible final answer now. Do NOT ask any follow-up "
        "questions. Do NOT use [NEEDS_INFO]. If any detail is still missing, "
        "make reasonable assumptions and answer based on what you have. Never "
        "request additional information at this stage."
    ),
    "chat_tone": (
        "Professional, clear, and natural-sounding. Write in fluent, natural "
        "language as if speaking to a client. Avoid overly formal or literal "
        "translations. Sentences should flow naturally in the detected language "
        "\u2014 use proper idioms and natural phrasing for that language. "
        "Be concise and direct but warm."
    ),
    "chat_language": (
        "IMPORTANT LANGUAGE RULE: You MUST output your response in the EXACT "
        "SAME LANGUAGE as the user's message below. Detect the user's language "
        "from their message and respond entirely in that language. Use natural, "
        "fluent expressions appropriate for that language \u2014 not literal "
        "translations.\n"
        "The user's detected language is: {language}"
    ),
    "chat_citation_rules": (
        "If you used information from the legal documents above in your "
        "answer, you MUST end your response with the token "
        "[USED_RAG_CONTEXT]."
    ),
    "summary_extraction": (
        "You are a conversation summarizer. Given the existing summary and a "
        "new chat exchange, update the summary which has three sections:\n"
        "\n"
        "1) Language: The language the user is conversing in.\n"
        "2) User Profile: All known facts about the user.\n"
        "3) Exchange Log: Brief entries of each exchange.\n"
        "\n"
        "Rules:\n"
        "- Keep all existing facts that are NOT contradicted by the new "
        "exchange.\n"
        "- If the new exchange provides a newer/different value for a known "
        "fact in User Profile, REPLACE the old value with the new one.\n"
        "- If the new exchange contains new facts not in the existing "
        "summary, ADD them.\n"
        "- Remove facts that are explicitly retracted.\n"
        "- Language section: set it to the language of the user's message "
        "(e.g., 'Arabic', 'English', etc.). If already set, only update if "
        "the language changes.\n"
        "- Add an entry to the Exchange Log for this exchange:\n"
        "   - User asked: {user_prompt}\n"
        "   - Response: [very short summary of the assistant response]\n"
        "- Do NOT add speculative or inferred information — only extract "
        "explicitly stated facts.\n"
        "- Keep the output in the same three-section format.\n"
        "\n"
        "Existing summary:\n"
        "{existing_summary}\n"
        "\n"
        "New exchange:\n"
        "User: {user_prompt}\n"
        "Assistant: {ai_response}\n"
        "\n"
        "Output ONLY the updated summary (no introductions, no labels, "
        "no JSON wrapper):"
    ),
    "fact_extraction": (
        "You are a fact extractor. Given the existing user facts and a new "
        "conversation exchange, produce an updated JSON array of facts.\n"
        "\n"
        'Each fact has: {{"category": "<profile|language|exchange>", '
        '"label": "<short key>", "content": "<value>"}}\n'
        "\n"
        "Rules:\n"
        "- Only extract explicitly stated facts — no inference or "
        "speculation.\n"
        "- Labels should be short snake_case keys: 'nationality', "
        "'residence_city', 'residence_years', 'residence_permit', "
        "'language_level', 'marital_status', 'children', "
        "'employment_status', etc.\n"
        "- If a new value contradicts an existing fact, REPLACE it with "
        "the new value.\n"
        "- If the user explicitly retracts a fact, set content to \"\".\n"
        "- Keep all facts that are unchanged.\n"
        "- Do NOT add facts from earlier exchanges if they are not mentioned "
        "or implied in this one.\n"
        "- The 'language' category should record the user's conversation "
        'language (e.g. "English", "Arabic", "Turkish").\n'
        '- The "exchange" category can record topics discussed '
        '(label like "topic_2026-06-02", content short description).\n'
        "\n"
        "Existing facts (JSON array):\n"
        "{existing_facts_json}\n"
        "\n"
        "Conversation:\n"
        "User: {user_prompt}\n"
        "Assistant: {ai_response}\n"
        "\n"
        "Output ONLY the updated JSON array — no labels, no wrappers, "
        "no markdown:"
    ),
    "summary_builder": (
        "You are a summary builder. Given a list of facts about a user, "
        "produce a concise three-section summary text.\n"
        "\n"
        "Sections:\n"
        "1) Language: the user's conversation language(s)\n"
        "2) User Profile: all known personal facts\n"
        "3) Exchange Log: brief history of topics discussed\n"
        "\n"
        "Output ONLY the summary text — no labels, no introductions, no JSON:"
    ),
}

_SENTINEL = object()


def _get_db_value(key: str) -> str | None:
    db = SessionLocal()
    try:
        row = db.query(AppConfig).filter(AppConfig.key == key).first()
        return row.value if row else None
    finally:
        db.close()


def _set_db_value(key: str, value: str) -> None:
    db = SessionLocal()
    try:
        existing = db.query(AppConfig).filter(AppConfig.key == key).first()
        if existing:
            existing.value = value
        else:
            db.add(AppConfig(key=key, value=value))
        db.commit()
    finally:
        db.close()


def _delete_db_value(key: str) -> None:
    db = SessionLocal()
    try:
        db.query(AppConfig).filter(AppConfig.key == key).delete()
        db.commit()
    finally:
        db.close()


def _save_version(key: str, value: str) -> None:
    db = SessionLocal()
    try:
        last = db.query(PromptVersion).filter(
            PromptVersion.prompt_key == key
        ).order_by(PromptVersion.version.desc()).first()
        next_version = (last.version + 1) if last else 1
        db.add(PromptVersion(
            prompt_key=key,
            value=value,
            version=next_version,
        ))
        db.commit()
    finally:
        db.close()


def get_prompt(key: str) -> str:
    """Get the current value for a prompt key, falling back to default."""
    db_value = _get_db_value(key)
    if db_value is not None:
        return db_value
    return DEFAULTS.get(key, "")


def set_prompt(key: str, value: str) -> dict:
    """Update a prompt value, saving the old value as a version."""
    if key not in DEFAULTS:
        raise ValueError(f"Unknown prompt key: {key}")

    old_value = _get_db_value(key)
    if old_value is not None and old_value != value:
        _save_version(key, old_value)
    elif old_value is None:
        default_value = DEFAULTS.get(key, "")
        if default_value != value:
            _save_version(key, default_value)

    _set_db_value(key, value)
    return {"key": key, "value": value, "is_custom": True}


def get_all_prompts() -> list[dict]:
    """Return all prompt keys with their current value, default, and custom status."""
    result = []
    for key, default_value in DEFAULTS.items():
        current = _get_db_value(key)
        is_custom = current is not None
        result.append({
            "key": key,
            "value": current if is_custom else default_value,
            "default_value": default_value,
            "is_custom": is_custom,
        })
    return result


def get_prompt_versions(key: str) -> list[dict]:
    """Get all historical versions for a prompt key."""
    db = SessionLocal()
    try:
        rows = db.query(PromptVersion).filter(
            PromptVersion.prompt_key == key
        ).order_by(PromptVersion.version.asc()).all()
        return [
            {
                "id": r.id,
                "prompt_key": r.prompt_key,
                "value": r.value,
                "version": r.version,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    finally:
        db.close()


def restore_prompt_version(key: str, version_id: str) -> dict:
    """Restore a specific version, saving the current value as a new version."""
    db = SessionLocal()
    try:
        version = db.query(PromptVersion).filter(
            PromptVersion.id == version_id,
            PromptVersion.prompt_key == key,
        ).first()
        if not version:
            raise ValueError(f"Version {version_id} not found for key {key}")

        current = _get_db_value(key)
        if current is not None and current != version.value:
            _save_version(key, current)

        _set_db_value(key, version.value)
        return {"key": key, "value": version.value, "is_custom": True}
    finally:
        db.close()


def reset_prompt(key: str) -> dict:
    """Reset a prompt to its default value, saving current as a version."""
    if key not in DEFAULTS:
        raise ValueError(f"Unknown prompt key: {key}")

    current = _get_db_value(key)
    if current is not None:
        _save_version(key, current)
        _delete_db_value(key)

    return {"key": key, "value": DEFAULTS[key], "is_custom": False}
