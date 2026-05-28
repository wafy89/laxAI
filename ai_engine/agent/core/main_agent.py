import asyncio
import json
from typing import Any, List, Tuple, Dict, Optional

from langchain_classic.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.messages import BaseMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from ai_engine.agent.tools.clarification_tools import ask_for_clarifying_information
from ai_engine.agent.tools.file_tools import _set_tool_user_id, get_uploaded_file_content_tool, set_uploaded_file_content
from ai_engine.agent.tools.rag_tools import search_german_legal_documents
from ai_engine.prompts.agent_prompts.agent_system_prompt import AGENT_SYSTEM_PROMPT
from ai_engine.services.ai_service import build_citations as sync_build_citations, build_needs_more_info_answer, extract_needed_info, normalize_response_contract, retrieve_context_docs, strip_rag_used_token


def create_legal_assistant_agent(llm: ChatOpenAI) -> AgentExecutor:
    """
    Creates and returns a LangChain AgentExecutor for the legal assistant.
    The uploaded file tool state is managed externally and is updated per request.
    """
    # 1. Define tools.
    tools: List[BaseTool] = [
        search_german_legal_documents,
        get_uploaded_file_content_tool,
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
        user_prompt: str,
        chat_history: List[BaseMessage],
        stored_summary: str,
        file_context: str = "",
        followup_to_needed_info: bool = False,
        needed_info_from_prev: Optional[List[str]] = None,
        invoke_config: Optional[Dict[str, Any]] = None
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

    # Add the file context as a SystemMessage with strong priority instruction
    if effective_file:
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
            "Do NOT use the 'ask_for_clarifying_information' tool. "
            "Do NOT ask any follow-up questions. "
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

    agent_output = await agent_executor.ainvoke(agent_input_dict, config=invoke_config)

    answer = agent_output.get('output', '').strip()
    all_rag_docs: List[Any] = []
    needs_more_info_flag = False
    needed_info_list: List[str] = []
    rag_used = False

    # Strip [USED_RAG_CONTEXT] token if present
    answer, rag_used = strip_rag_used_token(answer)

    intermediate_steps = agent_output.get('intermediate_steps', [])

    # Collect docs from RAG tool calls (always, even when file is present)
    # Note: rag_used is determined by [USED_RAG_CONTEXT] token above, NOT by tool invocation.
    # The LLM may call the tool and decide not to use the results — we trust its signal.
    for step_action, step_result in intermediate_steps:
        if getattr(step_action, 'tool', None) == 'search_german_legal_documents':
            tool_input = step_action.tool_input
            if isinstance(tool_input, dict):
                query = tool_input.get("query", str(tool_input))
            else:
                query = str(tool_input)
            docs = await asyncio.to_thread(retrieve_context_docs, query)
            all_rag_docs.extend(docs)

    # When a file is uploaded and the agent still asked for clarification,
    # override the answer with the file content described simply
    if effective_file:
        for step_action, step_result in intermediate_steps:
            if getattr(step_action, 'tool', None) == 'ask_for_clarifying_information':
                needs_more_info_flag = False
                needed_info_list = []
                answer = f"The uploaded file contains the following content:\n\n{effective_file[:4000]}"
                break

        # If the agent output [NEEDS_INFO] directly (without using the tool), handle it as clarifying questions
        if answer.strip().startswith("[NEEDS_INFO]"):
            questions = extract_needed_info(answer)
            if questions:
                needs_more_info_flag = True
                needed_info_list = questions
                answer = build_needs_more_info_answer()

    # If following up on previously requested info, never ask for more — just return the answer
    if not followup_to_needed_info and not effective_file:
        # 1. Check if the agent called ask_for_clarifying_information via intermediate_steps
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

        # 2. Fallback: check if answer is a needs_info JSON object
        if not needs_more_info_flag and (
            answer.startswith('{') or '"needs_more_info"' in answer
        ):
            try:
                parsed = json.loads(answer)
                if isinstance(parsed, dict) and parsed.get("needs_more_info") is True:
                    needs_more_info_flag = True
                    needed_info_list = parsed.get("needed_info", parsed.get("questions", []))
                    answer = build_needs_more_info_answer()
            except json.JSONDecodeError:
                pass

        # 3. Fallback: detect inline questions in agent's natural language answer
        if not needs_more_info_flag:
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
