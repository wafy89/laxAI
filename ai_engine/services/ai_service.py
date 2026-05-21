"""AI Chat service with intelligent context management via summarization."""
import json
import os
import re
from typing import Any

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field



from ai_engine.services.chat_history_service import get_message_history
from ai_engine.services.langfuse_service import (
    build_langfuse_runnable_config,
    create_chat_trace,
    create_rag_trace
)
from ai_engine.services.summarization_service import (
    generate_summary,
    get_or_create_summary,
    update_summary,
    get_stored_summary
)
from ai_engine.services.token_counter import (
    should_summarize,
    split_messages_for_summarization
)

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
MAX_RECENT_MESSAGES = 4  # Keep last N messages verbatim
MAX_CITATION_CHARS = 1700
NEEDS_INFO_FORMAT_INSTRUCTION = """
If the user's situation lacks necessary information for a complete answer, you MUST use ONLY this format — do NOT answer the question, do NOT give partial advice:

[NEEDS_INFO]
["<question 1>", "<question 2>", "..."]

Rules:
- NEVER provide any answer or advice when information is missing. Output ONLY [NEEDS_INFO] + the JSON list.
- Return only [NEEDS_INFO] and one valid JSON list of all missing-info questions.
- No introductions, no explanations, no final answer, no labels, no partial advice.
- Each list item must be one direct question.
- Keep each item short and specific.
- Use the same language as the user for list items.
- Include every required question in this single list (no staged batches).
- Do not ask generic requirement-check questions.
- Ask for concrete, verifiable inputs: exact level/value/date/status/document.
- Prefer options or formats when relevant (examples: A1/A2/B1/B2/C1/C2, YYYY-MM-DD).

Example (EN):
User: I have a problem with my landlord.
Assistant:
[NEEDS_INFO]
["Which country or state applies to your case?", "What happened exactly, and when?", "Do you have a written lease agreement?"]

Example (AR):
User: عندي مشكلة قانونية مع صاحب البيت.
Assistant:
[NEEDS_INFO]
["في أي دولة أو ولاية تقع القضية؟", "ما الذي حدث بالضبط ومتى؟", "هل يوجد عقد إيجار مكتوب؟"]

Bad vs Good (EN):
Bad: "You can apply for citizenship but first tell me your language level." (wrong — gave advice AND asked)
Good: [NEEDS_INFO] with only the questions (correct — no advice)
Bad: "Do you meet the language requirements for citizenship?"
Good: "What is your certified German language level (A1, A2, B1, B2, C1, or C2)?"
""".strip()
FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION = (
    "The user is answering previously requested details. You MUST provide the best possible final answer now. "
    "Do NOT ask any follow-up questions. Do NOT use [NEEDS_INFO]. "
    "If any detail is still missing, make reasonable assumptions and answer based on what you have. "
    "Never request additional information at this stage."
)

PERSISTENCE_GUARDRAIL_INSTRUCTION = (
    "Behavior and memory guardrail:\n"
    "- Keep legal reasoning consistent across turns.\n"
    "- Preserve previously confirmed user facts unless the user explicitly corrects them.\n"
    "- If old and new user facts conflict, keep the newest explicit user statement and mention the update briefly.\n"
    "- Do not silently drop critical case facts (dates, status, documents, jurisdiction, prior decisions).\n"
    "- Use prior context and summary as authoritative conversation memory."
)
CURRENT_QUESTION_PRIORITY_INSTRUCTION = (
    "Priority instruction: Your primary focus is the user's most recent question at the end of the conversation. "
    "Use conversation history, summaries, and legal documents only as supporting context. "
    "Do not let historical context override or distract from answering the user's latest query."
)
APP_CRITICAL_CONTEXT = (
    "Core app instruction:\n"
    "- This assistant is a legal assistant.\n"
    "- Prioritize factual consistency and stable behavior across long conversations.\n"
    "- Keep previously established case facts unless the user explicitly updates them."
)


class NeedsInfoNormalization(BaseModel):
    needs_more_info: bool = False
    needed_info: list[str] = Field(default_factory=list)


class NeededInfoRefinement(BaseModel):
    needed_info: list[str] = Field(default_factory=list)


class RecallQueryDetection(BaseModel):
    is_recall: bool = False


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
        result = parser.invoke([
            SystemMessage(content=(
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
            )),
            SystemMessage(content=f"User prompt:\n{user_prompt}\n\nAssistant response:\n{assistant_response}")
        ])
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
        result = parser.invoke([
            SystemMessage(content=(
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
            )),
            SystemMessage(content=(
                f"User prompt:\n{user_prompt}\n\n"
                f"Needed questions:\n{json.dumps(needed_info, ensure_ascii=False)}"
            ))
        ])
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
        result = parser.invoke([
            SystemMessage(content=(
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
            )),
            SystemMessage(content=(
                f"Stored summary:\n{stored_summary or 'None'}\n\n"
                f"User prompt:\n{user_prompt}"
            ))
        ])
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


async def build_context_messages(user_id: str) -> list:
    """
    Build optimized context for LLM:
    - Use stored summary for old context (cheap) - optional
    - Keep recent messages verbatim (accurate)
    Returns: List of non-system messages only (system message added separately)
    """
    message_history = get_message_history(user_id)
    all_messages = message_history.messages

    if not all_messages:
        return []

    # Check if we need to summarize
    if should_summarize(all_messages):
        # Split: old messages to summarize, recent to keep
        to_summarize, to_keep = split_messages_for_summarization(
            all_messages,
            keep_recent=MAX_RECENT_MESSAGES
        )

        # Get existing summary
        stored_summary = get_stored_summary(user_id)

        # If there are new messages to summarize, update the summary
        if to_summarize:
            # Combine old summary with new messages
            context_to_summarize = []
            if stored_summary:
                context_to_summarize.append(
                    SystemMessage(content=f"Previous context: {stored_summary}")
                )
            context_to_summarize.extend(to_summarize)

            # Generate new summary (one-time cost)
            new_summary = await generate_summary(context_to_summarize)

            # Get last message ID for tracking
            last_msg_id = to_summarize[-1].id if hasattr(to_summarize[-1], 'id') else None

            # Save to database for future reuse
            update_summary(user_id, new_summary, str(last_msg_id))

        # Build final context: return recent messages only (no system message here)
        recent_messages = [m for m in to_keep if not isinstance(m, SystemMessage)]
        return recent_messages
    else:
        # Under token limit, use all messages as-is (skip system messages)
        return [m for m in all_messages if not isinstance(m, SystemMessage)]


async def process_chat(user_id: str, prompt: str, file_context: str = "") -> dict[str, Any]:
    """
    Process chat with smart context management:
    1. Full history saved to SQL (for display)
    2. Summarized context sent to LLM (for cost savings)
    3. RAG context retrieved and injected for legal questions
    """
    # Create Langfuse trace for the entire chat operation
    chat_trace = create_chat_trace(
        mode="legacy",
        user_id=user_id,
        endpoint="/api/v1/chat",
        prompt=prompt,
        file_context=file_context
    )

    try:
        # Get message history
        message_history = get_message_history(user_id)
        history_before_user_message = message_history.messages
        followup_to_needed_info = last_ai_requested_needed_info(history_before_user_message)

        # Initialize summary record if needed.
        summary_model = get_or_create_summary(user_id)
        stored_summary = summary_model.summary or ""

        # Add user message to history (permanent storage)
        message_history.add_user_message(prompt.strip())

        # Handle recall queries directly from stored summary
        if await is_recall_query(prompt) and stored_summary:
            result = build_recall_answer(stored_summary)
            return result

        # Retrieve relevant documents from vector store (RAG)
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

        # Build optimized context (chat history only, no system message)
        context_messages = await build_context_messages(user_id)

        # Pre-answer intake gate: enforce needs_more_info contract before final answer generation.
        precheck = precheck_needed_info_intake(
            user_prompt=prompt.strip(),
            stored_summary=stored_summary,
            followup_to_needed_info=followup_to_needed_info
        )
        if precheck.needs_more_info and precheck.needed_info:
            needed_info = refine_needed_info_questions(prompt, precheck.needed_info)
            response_for_history = f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
            message_history.add_ai_message(response_for_history)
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

        # Add file context BEFORE chat history when present to prioritize current file
        if file_context.strip():
            context_messages.insert(0, HumanMessage(
                content=(
                    "CURRENT FILE CONTENT (this is the primary context for this question - prioritize this over old conversation):\n"
                    f"{file_context.strip()}"
                )
            ))

        # Add ONE system message based on context
        if retrieved_docs:
            # RAG context takes priority for legal questions
            rag_prompt = build_rag_system_prompt(
                retrieved_docs,
                force_final_answer=followup_to_needed_info
            )
            context_messages.insert(0, SystemMessage(content=rag_prompt))
        elif stored_summary:
            # Include conversation summary if available
            mode_instruction = (
                FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION
                if followup_to_needed_info
                else NEEDS_INFO_FORMAT_INSTRUCTION
            )
            summary_context = f"Previous conversation context: {stored_summary} "
            context_messages.insert(0, SystemMessage(
                content=f"{CURRENT_QUESTION_PRIORITY_INSTRUCTION}\nYou are a legal assistant AI. Respond in the same language as the user's message, unless the user explicitly requests a specific language. {summary_context}"
                        "If the question lacks sufficient detail or context to provide an accurate legal answer, ask for the missing details first.\n"
                        f"{mode_instruction}"
            ))
        else:
            # Generic system message for new conversations
            mode_instruction = (
                FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION
                if followup_to_needed_info
                else NEEDS_INFO_FORMAT_INSTRUCTION
            )
            context_messages.insert(0, SystemMessage(
                content=f"{CURRENT_QUESTION_PRIORITY_INSTRUCTION}\nYou are a legal assistant AI. Provide accurate, concise legal information. Respond in the same language as the user's message, unless the user explicitly requests a specific language. "
                        "If the question lacks sufficient detail or context to provide an accurate legal answer, ask for the missing details first.\n"
                        f"{mode_instruction}"))

        # Get AI response with optimized context
        trace_config = build_langfuse_runnable_config(
            mode="legacy",
            user_id=user_id,
            endpoint="/api/v1/chat",
        )
        if trace_config:
            response = llm.invoke(context_messages, config=trace_config)
        else:
            response = llm.invoke(context_messages)
        response_text = response.content

        # Check if model needs more information
        needs_more_info = False
        needed_info: list[str] = []
        final_answer = response_text
        response_for_history = response_text

        if response_text.strip().startswith("[NEEDS_INFO]") and not followup_to_needed_info:
            needs_more_info = True
            needed_info = extract_needed_info(response_text)
            if not needed_info:
                normalized = normalize_response_contract(prompt, response_text)
                if normalized.needs_more_info:
                    needed_info = normalized.needed_info
            needed_info = refine_needed_info_questions(prompt, needed_info)
            final_answer = build_needs_more_info_answer()
            if needed_info:
                response_for_history = f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"
        elif response_text.strip().startswith("[NEEDS_INFO]") and followup_to_needed_info:
            final_answer = response_text.replace("[NEEDS_INFO]", "", 1).strip()
        elif not followup_to_needed_info:
            normalized = normalize_response_contract(prompt, response_text)
            if normalized.needs_more_info:
                needs_more_info = True
                needed_info = normalized.needed_info
                needed_info = refine_needed_info_questions(prompt, needed_info)
                final_answer = build_needs_more_info_answer()
                response_for_history = f"[NEEDS_INFO]\n{json.dumps(needed_info, ensure_ascii=False)}"

        # Save AI response to history (permanent storage)
        message_history.add_ai_message(response_for_history)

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


def build_rag_system_prompt(documents: list, force_final_answer: bool = False) -> str:
    """Format retrieved documents into RAG system prompt."""
    mode_instruction = (
        FINAL_ANSWER_AFTER_DETAILS_INSTRUCTION
        if force_final_answer
        else NEEDS_INFO_FORMAT_INSTRUCTION
    )
    context_parts = [
        f"{CURRENT_QUESTION_PRIORITY_INSTRUCTION}\nYou are a legal assistant AI with access to legal documents. Respond in the same language as the user's message, unless the user explicitly requests a specific language. Use the following relevant legal text to answer the user's question. "
        "If the question lacks sufficient detail or context to provide an accurate legal answer, ask for the missing details first.\n"
        f"{mode_instruction}\n\n"
    ]

    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get('source', 'Unknown')
        legal_unit = doc.metadata.get('legal_unit', 'N/A')
        unit_num = doc.metadata.get('unit_number', '')
        content = doc.page_content.strip()

        context_parts.append(f"\n--- Document {i} [{legal_unit} {unit_num}] (Source: {source}) ---")
        context_parts.append(content)

    context_parts.append("\nIf the provided legal text doesn't contain the answer, say so clearly.")
    return "\n".join(context_parts)


def retrieve_context_docs(prompt: str, k: int = 3) -> list[Any]:
    """Retrieve context chunks from vector store."""
    from ai_engine.db.vector_store import get_documents_store

    vector_store = get_documents_store()
    docs = vector_store.similarity_search(prompt, k=k)
    return [doc for doc in docs if not doc.metadata.get("_init")]


def build_citations(retrieved_docs: list[Any]) -> list[dict[str, Any]]:
    """Build API-safe citation objects from retrieved documents."""
    citations: list[dict[str, Any]] = []
    for doc in retrieved_docs:
        chunk_text = doc.page_content.strip()
        if len(chunk_text) > MAX_CITATION_CHARS:
            chunk_text = f"{chunk_text[:MAX_CITATION_CHARS].rstrip()}..."

        citations.append({
            "source_file": str(doc.metadata.get("source", "Unknown")),
            "legal_unit": doc.metadata.get("legal_unit"),
            "chunk_text": chunk_text
        })
    return citations


async def is_recall_query(prompt: str) -> bool:
    try:
        parser = normalizer_llm.with_structured_output(RecallQueryDetection)
        result = parser.invoke([
            SystemMessage(content=(
                "Detect if the user is asking what information the AI system has stored about them. "
                "This includes asking what the system knows, remembers, or has recorded about the user, "
                "their case, or their situation — in any language.\n\n"
                "Examples (is_recall=true):\n"
                "- 'what do you know about me?'\n"
                "- 'tell me what you remember about my case'\n"
                "- 'was weißt du über mich?'\n"
                "- 'qu'est-ce que tu sais de moi ?'\n"
                "- 'ما الذي تعرفه عني؟'\n"
                "- 'recap my situation'\n"
                "- 'summarize what you know about me'\n"
                "- 'what information do you have about us?'\n\n"
                "Non-examples (is_recall=false):\n"
                "- 'what can you do?'\n"
                "- 'tell me about yourself'\n"
                "- 'help me with my case'\n"
                "- 'what is German citizenship law?'\n\n"
                "Return JSON: {\"is_recall\": true/false}"
            )),
            HumanMessage(content=prompt.strip())
        ])
        return isinstance(result, RecallQueryDetection) and result.is_recall
    except Exception:
        return False


def build_recall_answer(stored_summary: str) -> dict[str, Any]:
    if not stored_summary or stored_summary.strip() == "":
        return {
            "answer": "I don't have any stored information about you yet.",
            "citations": [],
            "needs_more_info": False,
            "needed_info": [],
        }
    return {
        "answer": f"Here's what I know about you so far:\n\n{stored_summary}",
        "citations": [],
        "needs_more_info": False,
        "needed_info": [],
    }
