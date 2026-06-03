import asyncio
import json
from typing import Any, List, Tuple, Dict, Optional

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.messages import BaseMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import BaseTool
from langchain_groq import ChatGroq

from ai_engine.agent.tools.clarification_tools import ask_for_clarifying_information
from ai_engine.agent.tools.file_tools import _set_tool_user_id, set_uploaded_file_content
from ai_engine.agent.tools.rag_tools import search_german_legal_documents
from ai_engine.prompts.agent_prompts.agent_system_prompt import AGENT_SYSTEM_PROMPT
from ai_engine.services.ai_service import build_citations as sync_build_citations, build_needs_more_info_answer, extract_needed_info, normalize_response_contract, retrieve_context_docs, strip_rag_used_token
from ai_engine.services.cost_tracker import TokenUsageCallback, record_usage_from_counts


def create_legal_assistant_agent(llm: ChatGroq) -> AgentExecutor:
    """
    Creates and returns a LangChain AgentExecutor for the legal assistant.
    The uploaded file tool state is managed externally and is updated per request.
    """
    # 1. Define tools.
    # ask_for_clarifying_information: structured tool for clarification (most reliable).
    # get_uploaded_file_content_tool: not used — file content is injected as SystemMessage.
    # [NEEDS_INFO] token parsing kept as fallback.
    tools: List[BaseTool] = [
        search_german_legal_documents,
        ask_for_clarifying_information,
    ]

    # 2. Build prompt and create tool-calling agent.
    prompt = ChatPromptTemplate.from_messages([
        ("system", AGENT_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    agent = create_tool_calling_agent(
        llm=llm,
        tools=tools,
        prompt=prompt,
    )
    agent_executor = AgentExecutor.from_agent_and_tools(
        agent=agent,
        tools=tools,
        verbose=True,  # Set to False in production
        handle_parsing_errors=True,
        max_iterations=10,  # Prevent infinite loops
        early_stopping_method="generate",  # Generate a response if max_iterations is reached
    )
    return agent_executor


async def run_legal_assistant_agent(
        agent_executor: AgentExecutor,
        user_id: str,
        session_id: str,
        user_prompt: str,
        chat_history: List[BaseMessage],
        stored_summary: str,
        file_context: str = "",
        followup_to_needed_info: bool = False,
        needed_info_from_prev: Optional[List[str]] = None,
        invoke_config: Optional[Dict[str, Any]] = None,
        is_fresh_upload: bool = False,
        model_name: str = "llama-3.3-70b-versatile",
) -> Tuple[str, List[Dict[str, Any]], bool, List[str], bool]:
    """
    Runs the legal assistant agent with the given inputs and returns its processed output.
    Returns: (answer, citations, needs_more_info, needed_info, rag_used)
    """
    if needed_info_from_prev is None:
        needed_info_from_prev = []

    # Store file content for this session (or clear if no file)
    set_uploaded_file_content(user_id, file_context)

    # Resolve effective file content: current upload > stored session file > empty
    from ai_engine.agent.tools.file_tools import get_uploaded_file_content, has_uploaded_file
    if file_context.strip():
        effective_file = file_context.strip()
    elif has_uploaded_file(user_id):
        effective_file = get_uploaded_file_content(user_id)
    else:
        effective_file = ""

    full_agent_history_for_input: List[BaseMessage] = []

    if stored_summary:
        full_agent_history_for_input.append(SystemMessage(content=f"Previous conversation summary: {stored_summary}"))

    # Add file context as SystemMessage only for fresh uploads (recovered files
    # from history are already visible in the chat history messages).
    if effective_file and is_fresh_upload:
        full_agent_history_for_input.append(SystemMessage(
            content=(
                "A FILE HAS BEEN UPLOADED. You MUST read and analyze its content FIRST before doing anything else.\n"
                "The user's question is about this file. Answer directly from the file content.\n"
                "Do NOT ask clarifying questions about information already in the file.\n"
                "Do NOT ask for the user's immigration status, criminal record, or other unrelated details.\n"
                "Explain what the file is about, summarize its key points, and recommend actions based on its content.\n"
                "Only ask for clarification if the file content is genuinely unclear or incomplete.\n"
                "If the conversation history below contains references to other uploaded files, "
                "give priority to this latest file content when deciding what to answer.\n\n"
                f"FILE CONTENT:\n{effective_file}"
            )
        ))

    if followup_to_needed_info and needed_info_from_prev:
        followup_instruction = (
            f"The user is following up on a request for more information. "
            f"Previously requested details: {', '.join(needed_info_from_prev)}. "
            "You MUST provide a complete final answer now. "
            "Do NOT ask any follow-up questions or output [NEEDS_INFO]. "
            "If any detail is still missing, make reasonable assumptions and answer based on available context."
        )
        full_agent_history_for_input.append(SystemMessage(content=followup_instruction))

    full_agent_history_for_input.extend(chat_history)

    # Let the file-content tool know which user's file to look up.
    # The LLM cannot supply the user_id itself, so we set it here before invoke.
    _set_tool_user_id(user_id)

    agent_input_dict = {
        "input": user_prompt,
        "chat_history": full_agent_history_for_input,
        # `file_context` is managed by `set_uploaded_file_content`, not passed directly to agent `invoke`.
    }

    print("\n" + "=" * 80)
    print(f"[AGENTIC LLM CONTEXT] user_id={user_id} | input={user_prompt[:100]}")
    print(f"  chat_history ({len(full_agent_history_for_input)} messages):")
    for i, msg in enumerate(full_agent_history_for_input):
        role = type(msg).__name__.replace("Message", "")
        preview = str(msg.content)[:200].replace("\n", " ")
        print(f"    [{i}] {role}: {preview}")
    print("=" * 80 + "\n")

    usage_callback = TokenUsageCallback()
    if invoke_config:
        callbacks = invoke_config.get("callbacks", [])
        callbacks.append(usage_callback)
        invoke_config["callbacks"] = callbacks
    else:
        invoke_config = {"callbacks": [usage_callback]}

    agent_output = await agent_executor.ainvoke(agent_input_dict, config=invoke_config)

    if usage_callback.prompt_tokens > 0 or usage_callback.completion_tokens > 0:
        model = model_name
        record_usage_from_counts(
            user_id, session_id, model,
            usage_callback.prompt_tokens, usage_callback.completion_tokens,
            "chat_agentic",
        )

    if agent_output is None:
        raise ValueError("Agent returned None — unexpected response from LLM provider")

    answer = agent_output.get('output', '').strip()
    all_rag_docs: List[Any] = []
    needs_more_info_flag = False
    needed_info_list: List[str] = []
    rag_used = False

    # Strip [USED_RAG_CONTEXT] token if present
    answer, rag_used = strip_rag_used_token(answer)

    intermediate_steps = agent_output.get('intermediate_steps', [])

    # 1. Most reliable: check if agent called ask_for_clarifying_information tool
    for step_action, step_result in intermediate_steps:
        if getattr(step_action, 'tool', None) == 'ask_for_clarifying_information':
            try:
                parsed = json.loads(str(step_result))
                if isinstance(parsed, dict) and parsed.get("needs_more_info") is True:
                    needs_more_info_flag = True
                    needed_info_list = parsed.get("needed_info", [])
                    answer = build_needs_more_info_answer()
                    break
            except (json.JSONDecodeError, TypeError):
                continue

    # 2. Collect docs from RAG tool calls (always, even when file is present)
    # Note: rag_used is determined by [USED_RAG_CONTEXT] token above, NOT by tool invocation.
    # The LLM may call the tool and decide not to use the results — we trust its signal.
    if not needs_more_info_flag:
        for step_action, step_result in intermediate_steps:
            if getattr(step_action, 'tool', None) == 'search_german_legal_documents':
                tool_input = step_action.tool_input
                if isinstance(tool_input, dict):
                    query = tool_input.get("query", str(tool_input))
                else:
                    query = str(tool_input)
                try:
                    docs = await asyncio.to_thread(retrieve_context_docs, query)
                    all_rag_docs.extend(docs)
                except Exception:
                    pass

    # 3. Fallback: check for [NEEDS_INFO] token in answer
    if not needs_more_info_flag and "[NEEDS_INFO]" in answer:
        questions = extract_needed_info(answer)
        if questions:
            needs_more_info_flag = True
            needed_info_list = questions
            answer = build_needs_more_info_answer()

    # 4. Fallback: check if answer is a needs_info JSON object (legacy format)
    if not needs_more_info_flag and (
        answer.strip().startswith('{') or '"needs_more_info"' in answer
    ):
        try:
            parsed = json.loads(answer)
            if isinstance(parsed, dict) and parsed.get("needs_more_info") is True:
                needs_more_info_flag = True
                needed_info_list = parsed.get("needed_info", parsed.get("questions", []))
                answer = build_needs_more_info_answer()
        except json.JSONDecodeError:
            pass

    # 5. Last fallback: detect inline questions in agent's natural language answer
    if not needs_more_info_flag and not effective_file:
        try:
            normalized = normalize_response_contract(user_prompt, answer)
            if normalized.needs_more_info and normalized.needed_info:
                needs_more_info_flag = True
                needed_info_list = normalized.needed_info
                answer = build_needs_more_info_answer()
        except Exception:
            pass

    # Build grouped citations from all RAG tool results
    citations: List[Dict[str, Any]] = []
    if rag_used and not needs_more_info_flag and all_rag_docs:
        citations = sync_build_citations(all_rag_docs)

    return answer, citations, needs_more_info_flag, needed_info_list, rag_used
