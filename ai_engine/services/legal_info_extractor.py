"""Background legal-info extractor. Runs per-exchange, updates user summary + facts."""

from langchain_core.messages import HumanMessage

from ai_engine.services.fact_service import extract_facts_from_exchange
from ai_engine.services.summarization_service import (
    get_or_create_summary,
    update_summary,
)
from ai_engine.services.llm_factory import get_extractor_llm
from ai_engine.services.cost_tracker import record_usage

_EXTRACTION_PROMPT = """You are a conversation summarizer. Given the existing summary and a new chat exchange, update the summary which has three sections:

1) Language: The language the user is conversing in.
2) User Profile: All known facts about the user.
3) Exchange Log: Brief entries of each exchange.

Rules:
- Keep all existing facts that are NOT contradicted by the new exchange.
- If the new exchange provides a newer/different value for a known fact in User Profile, REPLACE the old value with the new one.
- If the new exchange contains new facts not in the existing summary, ADD them.
- Remove facts that are explicitly retracted.
- Language section: set it to the language of the user's message (e.g., "Arabic", "English", "French", "Spanish", etc.). If already set, only update if the language changes.
- Add an entry to the Exchange Log for this exchange:
   - User asked: {user_prompt}
   - Response: [very short summary of the assistant response]
- Do NOT add speculative or inferred information — only extract explicitly stated facts.
- Keep the output in the same three-section format.

Existing summary:
{existing_summary}

New exchange:
User: {user_prompt}
Assistant: {ai_response}

Output ONLY the updated summary (no introductions, no labels, no JSON wrapper):"""


def update_summary_from_exchange(
    user_id: str,
    user_prompt: str,
    ai_response: str,
    session_id: str | None = None,
    skip_text_summary: bool = False,
) -> None:
    """Extract legal info from one chat exchange and merge into the user summary.

    When skip_text_summary=True (e.g. private mode), only structured facts are
    extracted (tagged with session_id) and the text summary is untouched.

    Runs silently — never raises. Intended for BackgroundTasks / fire-and-forget.
    """
    if not skip_text_summary:
        try:
            summary_model = get_or_create_summary(user_id)
            existing = summary_model.summary or ""

            extractor_llm = get_extractor_llm()
            result = extractor_llm.invoke([
                HumanMessage(
                    content=_EXTRACTION_PROMPT.format(
                        existing_summary=existing,
                        user_prompt=user_prompt,
                        ai_response=ai_response,
                    )
                )
            ])
            record_usage(user_id, session_id or "", extractor_llm.model_name, result, "summary_extract")
            updated = result.content.strip()
            if updated and updated != existing:
                update_summary(user_id, updated, last_message_id="")
        except Exception:
            pass

    # Always extract structured facts, tagged with session_id
    extract_facts_from_exchange(user_id, user_prompt, ai_response, session_id=session_id)
