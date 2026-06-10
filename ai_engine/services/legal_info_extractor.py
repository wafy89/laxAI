"""Background legal-info extractor. Runs per-exchange, updates user summary + facts."""

from langchain_core.messages import HumanMessage

from ai_engine.services.fact_service import extract_facts_from_exchange
from ai_engine.services.summarization_service import (
    get_or_create_summary,
    update_summary,
)
from ai_engine.services.llm_factory import get_extractor_llm
from ai_engine.services.cost_tracker import record_usage
from ai_engine.services.prompt_service import get_prompt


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
            prompt_text = get_prompt("summary_extraction").format(
                existing_summary=existing,
                user_prompt=user_prompt,
                ai_response=ai_response,
            )
            result = extractor_llm.invoke([
                HumanMessage(content=prompt_text)
            ])
            record_usage(user_id, session_id or "", extractor_llm.model_name, result, "summary_extract")
            updated = result.content.strip()
            if updated and updated != existing:
                update_summary(user_id, updated, last_message_id="")
        except Exception:
            pass

    # Always extract structured facts, tagged with session_id
    extract_facts_from_exchange(user_id, user_prompt, ai_response, session_id=session_id)
