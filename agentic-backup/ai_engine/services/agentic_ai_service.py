"""Agentic chat service that runs alongside the legacy AI flow."""
import asyncio
import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from ai_engine.agent.core.main_agent import (
    create_legal_assistant_agent,
    run_legal_assistant_agent,
)
from ai_engine.services.ai_service import (
    build_context_messages,
    extract_needed_info,
    last_ai_requested_needed_info,
)
from ai_engine.services.chat_history_service import (
    get_message_history,
    add_ai_message_with_citations,
)
from ai_engine.services.fact_service import resolve_session_summary
from ai_engine.services.langfuse_service import (
    build_langfuse_runnable_config,
    create_chat_trace
)
from ai_engine.services.llm_factory import get_chat_llm

_agentic_llm = None
_agent_executor = None


def _get_agentic_llm():
    global _agentic_llm
    if _agentic_llm is None:
        _agentic_llm = get_chat_llm()
    return _agentic_llm


def _get_agent_executor():
    global _agent_executor
    if _agent_executor is None:
        _agent_executor = create_legal_assistant_agent(_get_agentic_llm())
    return _agent_executor


def _latest_needed_info_from_history(messages: list[Any]) -> list[str]:
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            content = message.content if isinstance(message.content, str) else str(message.content)
            if content.strip().startswith("[NEEDS_INFO]"):
                return extract_needed_info(content)
            return []
    return []


async def process_chat_agentic(user_id: str, session_id: str, prompt: str, file_context: str = "", is_private: bool = False) -> dict[str, Any]:
    """Process chat with the agentic flow while reusing shared history/summary stores."""
    # Create Langfuse trace for the entire agentic chat operation
    chat_trace = create_chat_trace(
        mode="agentic",
        user_id=user_id,
        endpoint="/api/v1/chat/agentic",
        prompt=prompt,
        file_context=file_context
    )

    try:
        message_history = get_message_history(session_id)
        history_before_user_message = message_history.messages
        followup_to_needed_info = last_ai_requested_needed_info(history_before_user_message)
        needed_info_from_prev = _latest_needed_info_from_history(history_before_user_message)

        stored_summary = "" if is_private else await asyncio.to_thread(resolve_session_summary, user_id, session_id)

        user_msg = prompt.strip()
        if file_context:
            user_msg = f"[Uploaded File Content]\n{file_context}\n\n[User Message]\n{prompt.strip()}"
        message_history.add_user_message(user_msg)

        context_messages = await build_context_messages(session_id)

        # Remove duplicate tail message (current user prompt is passed as `input`)
        if (
                context_messages
                and isinstance(context_messages[-1], HumanMessage)
                and str(context_messages[-1].content).strip() == user_msg
        ):
            context_messages = context_messages[:-1]

        answer, citations, needs_more_info, needed_info, rag_used = await run_legal_assistant_agent(
            agent_executor=_get_agent_executor(),
            user_id=user_id,
            session_id=session_id,
            user_prompt=prompt.strip(),
            chat_history=context_messages,
            stored_summary=stored_summary,
            file_context=file_context,
            followup_to_needed_info=followup_to_needed_info,
            needed_info_from_prev=needed_info_from_prev,
            model_name=_get_agentic_llm().model_name,
            invoke_config=build_langfuse_runnable_config(
                mode="agentic",
                user_id=user_id,
                endpoint="/api/v1/chat/agentic",
            ),
            is_fresh_upload=bool(file_context),
        )

        if needs_more_info:
            response_for_history = f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
            citations = []
        else:
            response_for_history = answer

        # Only return citations if the agent actually used RAG documents
        if not rag_used:
            citations = []

        add_ai_message_with_citations(message_history, response_for_history, citations)

        result = {
            "answer": answer,
            "citations": citations,
            "needs_more_info": needs_more_info,
            "needed_info": needed_info,
        }
        
        if chat_trace:
            chat_trace.update(output=result)
            chat_trace.end()
        
        return result
        
    except Exception as e:
        if chat_trace:
            chat_trace.end()
        raise
