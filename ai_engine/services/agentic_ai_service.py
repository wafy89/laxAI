"""Agentic chat service that runs alongside the legacy AI flow."""
import json
import os
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI

from ai_engine.agent.core.main_agent import (
    create_legal_assistant_agent,
    run_legal_assistant_agent,
)
from ai_engine.services.ai_service import (
    build_context_messages,
    extract_needed_info,
    last_ai_requested_needed_info,
)
from ai_engine.services.chat_history_service import get_message_history
from ai_engine.services.summarization_service import get_or_create_summary

_agentic_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.7,
    api_key=os.getenv("OPENAI_API_KEY"),
)
_agent_executor = create_legal_assistant_agent(_agentic_llm)


def _latest_needed_info_from_history(messages: list[Any]) -> list[str]:
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            content = message.content if isinstance(message.content, str) else str(message.content)
            if content.strip().startswith("[NEEDS_INFO]"):
                return extract_needed_info(content)
            return []
    return []


async def process_chat_agentic(user_id: str, prompt: str, file_context: str = "") -> dict[str, Any]:
    """Process chat with the agentic flow while reusing shared history/summary stores."""
    message_history = get_message_history(user_id)
    history_before_user_message = message_history.messages
    followup_to_needed_info = last_ai_requested_needed_info(history_before_user_message)
    needed_info_from_prev = _latest_needed_info_from_history(history_before_user_message)

    summary_model = get_or_create_summary(user_id)
    stored_summary = summary_model.summary or ""

    message_history.add_user_message(prompt.strip())

    context_messages = await build_context_messages(user_id)
    # The current user prompt is passed separately as `input`; remove duplicate tail message.
    if (
            context_messages
            and isinstance(context_messages[-1], HumanMessage)
            and str(context_messages[-1].content).strip() == prompt.strip()
    ):
        context_messages = context_messages[:-1]

    answer, citations, needs_more_info, needed_info = await run_legal_assistant_agent(
        agent_executor=_agent_executor,
        user_prompt=prompt.strip(),
        chat_history=context_messages,
        stored_summary=stored_summary,
        file_context=file_context,
        followup_to_needed_info=followup_to_needed_info,
        needed_info_from_prev=needed_info_from_prev,
    )

    if needs_more_info:
        response_for_history = f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
    else:
        response_for_history = answer
    message_history.add_ai_message(response_for_history)

    return {
        "answer": answer,
        "citations": citations,
        "needs_more_info": needs_more_info,
        "needed_info": needed_info,
    }
