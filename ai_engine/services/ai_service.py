"""AI Chat service with intelligent context management via summarization."""
import json
import os
import re
from typing import Any

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from ai_engine.prompts.prompt_builder import (
    build_system_message,
    build_summary_message,
    build_rag_message,
    build_history_messages,
    build_user_message,
    build_intake_gate_context,
    build_normalize_context,
    build_refine_context,
)
from ai_engine.services.chat_history_service import (
    get_message_history,
    add_user_message_deduplicated,
    add_ai_message_deduplicated,
    add_ai_message_with_citations,
)
from ai_engine.services.langfuse_service import (
    build_langfuse_runnable_config,
    create_chat_trace,
    create_rag_trace
)
from ai_engine.services.summarization_service import get_or_create_summary

# Main LLM for responses
llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.7,
    api_key=os.getenv("OPENAI_API_KEY")
)

# Deterministic parser for response contract normalization.
normalizer_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
    api_key=os.getenv("OPENAI_API_KEY")
)

# Constants
MAX_RECENT_MESSAGES = 4
MAX_CITATION_CHARS = 1700


class NeedsInfoNormalization(BaseModel):
    needs_more_info: bool = False
    needed_info: list[str] = Field(default_factory=list)


class NeededInfoRefinement(BaseModel):
    needed_info: list[str] = Field(default_factory=list)


def extract_needed_info(response_text: str) -> list[str]:
    """Extract needed-info items from a [NEEDS_INFO] model response."""
    body = response_text.replace("[NEEDS_INFO]", "", 1).strip()
    if not body:
        return []

    # Preferred format: JSON list.
    try:
        parsed = json.loads(body)
        if isinstance(parsed, list):
            items = _dedupe_items([
                str(item).strip()
                for item in parsed
                if isinstance(item, str) and item.strip()
            ])
            if items:
                return items
    except Exception:
        pass

    # Fallback for non-JSON responses: keep bullet/numbered lines only.
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    items: list[str] = []
    for line in lines:
        if line.startswith(("-", "*")) or re.match(r"^\d+[\)\.\s]", line):
            cleaned = line.lstrip("-*0123456789. )").strip()
            if cleaned:
                items.append(cleaned)

    if items:
        return _dedupe_items(items)

    # Last fallback: one plain line
    if "\n" not in body:
        return [body]
    return []


def _dedupe_items(items: list[str]) -> list[str]:
    seen = set()
    result: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def try_parse_needs_info_json(text: str) -> list[str] | None:
    """Try to parse a JSON needs_info response. Returns needed_info list or None."""
    text = text.strip()
    if not text or not (text.startswith('{') or '"needs_more_info"' in text):
        return None
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and parsed.get("needs_more_info") is True:
            items = parsed.get("needed_info") or parsed.get("questions") or []
            if isinstance(items, list) and items:
                return _dedupe_items([str(q).strip() for q in items if q and str(q).strip()])
    except (json.JSONDecodeError, TypeError):
        pass
    return None


def build_needs_more_info_answer() -> str:
    """Short user-facing message when additional facts are required."""
    return "The system needs more information to provide an accurate response."


def last_ai_requested_needed_info(messages: list[Any]) -> bool:
    """Return True if the latest AI message asked for [NEEDS_INFO]."""
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            content = message.content if isinstance(message.content, str) else str(message.content)
            return content.strip().startswith("[NEEDS_INFO]")
    return False


def normalize_response_contract(user_prompt: str, assistant_response: str) -> NeedsInfoNormalization:
    """
    Normalize assistant response into the API contract:
    - Detect if response is asking for more user info before final answer.
    - Extract only the list of needed questions.
    """
    try:
        parser = normalizer_llm.with_structured_output(NeedsInfoNormalization)
        result = parser.invoke(build_normalize_context(user_prompt, assistant_response))
        if not isinstance(result, NeedsInfoNormalization):
            return NeedsInfoNormalization()
        normalized_questions = _dedupe_items([
            q.strip() for q in result.needed_info if isinstance(q, str) and q.strip()
        ])
        if result.needs_more_info and normalized_questions:
            return NeedsInfoNormalization(needs_more_info=True, needed_info=normalized_questions)
        return NeedsInfoNormalization()
    except Exception as parse_error:
        print(f"Response normalization failed: {parse_error}")
        return NeedsInfoNormalization()


def refine_needed_info_questions(user_prompt: str, needed_info: list[str]) -> list[str]:
    """
    Rewrite needed-info questions to be concrete/measurable (non-generic).
    Example: avoid "Do you meet the requirements?" and ask for exact level/value/date.
    """
    if not needed_info:
        return []

    try:
        parser = normalizer_llm.with_structured_output(NeededInfoRefinement)
        result = parser.invoke(build_refine_context(user_prompt, needed_info))
        if not isinstance(result, NeededInfoRefinement):
            return needed_info

        refined = _dedupe_items([
            q.strip() for q in result.needed_info if isinstance(q, str) and q.strip()
        ])
        return refined if refined else needed_info
    except Exception as refine_error:
        print(f"Needed-info refinement failed: {refine_error}")
        return needed_info


def precheck_needed_info_intake(
        user_prompt: str,
        stored_summary: str,
        followup_to_needed_info: bool
) -> NeedsInfoNormalization:
    """
    Pre-answer intake gate.
    Decides if user-specific facts are required before giving an accurate response.
    """
    if followup_to_needed_info:
        return NeedsInfoNormalization()

    try:
        parser = normalizer_llm.with_structured_output(NeedsInfoNormalization)
        result = parser.invoke(build_intake_gate_context(user_prompt, stored_summary))
        if not isinstance(result, NeedsInfoNormalization):
            return NeedsInfoNormalization()

        normalized_questions = _dedupe_items([
            q.strip() for q in result.needed_info if isinstance(q, str) and q.strip()
        ])
        if result.needs_more_info and normalized_questions:
            return NeedsInfoNormalization(needs_more_info=True, needed_info=normalized_questions)
        return NeedsInfoNormalization()
    except Exception as intake_error:
        print(f"Intake precheck failed: {intake_error}")
        return NeedsInfoNormalization()


async def build_context_messages(session_id: str) -> list:
    """Return the last N non-system messages from history (deduplicated)."""
    message_history = get_message_history(session_id)
    return build_history_messages(message_history.messages, max_messages=MAX_RECENT_MESSAGES)


async def process_chat(user_id: str, session_id: str, prompt: str, file_context: str = "") -> dict[str, Any]:
    """
    Process chat with smart context management:
    1. Full history saved to SQL (for display)
    2. Prompt builder assembles system + RAG + history + user messages
    3. RAG context retrieved and injected for legal questions
    """
    chat_trace = create_chat_trace(
        mode="legacy",
        user_id=user_id,
        endpoint="/api/v1/chat",
        prompt=prompt,
        file_context=file_context
    )

    try:
        message_history = get_message_history(session_id)
        history_before_user_message = message_history.messages
        followup_to_needed_info = last_ai_requested_needed_info(history_before_user_message)

        summary_model = get_or_create_summary(user_id)
        stored_summary = summary_model.summary or ""

        user_msg = prompt.strip()
        if file_context:
            user_msg = (
                f"[Uploaded File Content]\n{file_context}\n\n"
                f"[User Message]\n{prompt.strip()}"
            )
        add_user_message_deduplicated(message_history, user_msg)

        from ai_engine.agent.tools.file_tools import (
            set_uploaded_file_content,
            get_uploaded_file_content,
            has_uploaded_file,
        )
        set_uploaded_file_content(user_id, file_context)

        if file_context.strip():
            effective_file = file_context.strip()
        elif has_uploaded_file(user_id):
            effective_file = get_uploaded_file_content(user_id)
        else:
            effective_file = ""

        retrieved_docs: list[Any] = []
        rag_trace = create_rag_trace(prompt.strip(), k=3)
        try:
            retrieved_docs = retrieve_context_docs(prompt.strip(), k=3)
        except Exception as rag_error:
            print(f"RAG retrieval error (non-blocking): {rag_error}")
            if rag_trace:
                rag_trace.end()
        else:
            if rag_trace:
                rag_trace.update(output={"num_docs": len(retrieved_docs)})
                rag_trace.end()

        citations = build_citations(retrieved_docs)

        if effective_file:
            precheck = None
        else:
            precheck = precheck_needed_info_intake(
                user_prompt=prompt.strip(),
                stored_summary=stored_summary,
                followup_to_needed_info=followup_to_needed_info
            )

        if precheck and precheck.needs_more_info and precheck.needed_info:
            needed_info = refine_needed_info_questions(prompt, precheck.needed_info)
            response_for_history = (
                f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
            )
            add_ai_message_with_citations(message_history, response_for_history, [])
            result = {
                "answer": build_needs_more_info_answer(),
                "citations": [],
                "needs_more_info": True,
                "needed_info": needed_info
            }
            if chat_trace:
                chat_trace.update(output=result)
                chat_trace.end()
            return result

        context = []
        context.append(
            build_system_message(
                followup_to_needed_info=followup_to_needed_info,
            )
        )
        summary_msg = build_summary_message(stored_summary)
        if summary_msg:
            context.append(summary_msg)
        rag_msg = build_rag_message(retrieved_docs)
        if rag_msg:
            context.append(rag_msg)
        context.extend(
            build_history_messages(
                history_before_user_message,
                max_messages=MAX_RECENT_MESSAGES,
            )
        )
        context.append(build_user_message(prompt, effective_file))

        trace_config = build_langfuse_runnable_config(
            mode="legacy",
            user_id=user_id,
            endpoint="/api/v1/chat",
        )

        print("\n" + "=" * 80)
        print(f"[LEGACY LLM CONTEXT] session_id={session_id} | {len(context)} messages")
        for i, msg in enumerate(context):
            role = type(msg).__name__.replace("Message", "")
            preview = str(msg.content).replace("\n", " ")
            print(f"  [{i}] {role}: {preview}")
        print("=" * 80 + "\n")

        if trace_config:
            response = llm.invoke(context, config=trace_config)
        else:
            response = llm.invoke(context)
        response_text = response.content

        needs_more_info = False
        needed_info: list[str] = []
        final_answer = response_text
        response_for_history = response_text

        if response_text.strip().startswith("[NEEDS_INFO]") and not followup_to_needed_info and not effective_file:
            needs_more_info = True
            needed_info = extract_needed_info(response_text)
            if not needed_info:
                normalized = normalize_response_contract(prompt, response_text)
                if normalized.needs_more_info:
                    needed_info = normalized.needed_info
            needed_info = refine_needed_info_questions(prompt, needed_info)
            final_answer = build_needs_more_info_answer()
            if needed_info:
                response_for_history = (
                    f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
                )
        elif response_text.strip().startswith("[NEEDS_INFO]") and effective_file:
            # File is present but LLM still needs more info — respect its judgment
            needs_more_info = True
            needed_info = extract_needed_info(response_text)
            if not needed_info:
                normalized = normalize_response_contract(prompt, response_text)
                if normalized.needs_more_info:
                    needed_info = normalized.needed_info
            needed_info = refine_needed_info_questions(prompt, needed_info)
            final_answer = build_needs_more_info_answer()
            if needed_info:
                response_for_history = (
                    f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
                )
        elif response_text.strip().startswith("[NEEDS_INFO]") and followup_to_needed_info:
            final_answer = response_text.replace("[NEEDS_INFO]", "", 1).strip()
        elif not followup_to_needed_info and not effective_file:
            json_items = try_parse_needs_info_json(response_text)
            if json_items is not None:
                needs_more_info = True
                needed_info = json_items
                needed_info = refine_needed_info_questions(prompt, needed_info)
                final_answer = build_needs_more_info_answer()
                response_for_history = (
                    f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
                )
            else:
                normalized = normalize_response_contract(prompt, response_text)
                if normalized.needs_more_info:
                    needs_more_info = True
                    needed_info = normalized.needed_info
                    needed_info = refine_needed_info_questions(prompt, needed_info)
                    final_answer = build_needs_more_info_answer()
                    response_for_history = (
                        f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
                    )

        if needs_more_info:
            citations = []
        else:
            clean_answer, rag_used = strip_rag_used_token(response_text)
            if rag_used:
                response_for_history = clean_answer
                final_answer = strip_rag_used_token(final_answer)[0]
            documents_were_retrieved = bool(retrieved_docs)
            if not rag_used and not documents_were_retrieved:
                citations = []

        add_ai_message_with_citations(message_history, response_for_history, citations)

        result = {
            "answer": final_answer,
            "citations": citations,
            "needs_more_info": needs_more_info,
            "needed_info": needed_info
        }

        if chat_trace:
            chat_trace.update(output=result)
            chat_trace.end()

        return result

    except Exception as e:
        if chat_trace:
            chat_trace.end()
        raise


def is_ai_configured() -> bool:
    """Check if AI service is properly configured"""
    return bool(os.getenv("OPENAI_API_KEY"))


def retrieve_context_docs(prompt: str, k: int = 3) -> list[Any]:
    """Retrieve context chunks from vector store.
    OpenAI embeddings handle cross-lingual search natively."""
    from ai_engine.db.vector_store import get_documents_store

    vector_store = get_documents_store()
    docs = vector_store.similarity_search(prompt, k=k)
    return [doc for doc in docs if not doc.metadata.get("_init")]


def build_citations(retrieved_docs: list[Any]) -> list[dict[str, Any]]:
    """Build citation objects from retrieved documents.
    Each citation includes file_id and download_url for file download."""
    citations: list[dict[str, Any]] = []
    for doc in retrieved_docs:
        chunk_text = doc.page_content.strip()
        if len(chunk_text) > MAX_CITATION_CHARS:
            chunk_text = f"{chunk_text[:MAX_CITATION_CHARS].rstrip()}..."

        file_id = str(doc.metadata.get("file_id", "") or "")

        page = doc.metadata.get("page")
        citations.append({
            "source_file": str(doc.metadata.get("source", "Unknown")),
            "file_id": file_id,
            "download_url": f"/api/v1/files/{file_id}" if file_id else None,
            "legal_unit": doc.metadata.get("legal_unit"),
            "chunk_text": chunk_text,
            "page_number": page + 1 if isinstance(page, int) else None,
        })
    return citations


def strip_rag_used_token(text: str) -> tuple[str, bool]:
    """Strip [USED_RAG_CONTEXT] from text and return (cleaned_text, rag_was_used)."""
    token = "[USED_RAG_CONTEXT]"
    if token in text:
        return text.replace(token, "").strip(), True
    return text, False
