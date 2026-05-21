import json
from typing import Any, List, Tuple, Dict, Optional

from langchain_classic.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from ai_engine.agent.tools.clarification_tools import ask_for_clarifying_information
from ai_engine.agent.tools.file_tools import get_uploaded_file_content, set_uploaded_file_content
from ai_engine.agent.tools.rag_tools import search_german_legal_documents
from ai_engine.prompts.agent_prompts.agent_system_prompt import AGENT_SYSTEM_PROMPT
from ai_engine.services.ai_service import build_needs_more_info_answer  # Import the utility function


def create_legal_assistant_agent(llm: ChatOpenAI) -> AgentExecutor:
    """
    Creates and returns a LangChain AgentExecutor for the legal assistant.
    The uploaded file tool state is managed externally and is updated per request.
    """
    # 1. Define tools.
    tools: List[BaseTool] = [
        search_german_legal_documents,
        get_uploaded_file_content,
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
        user_prompt: str,
        chat_history: List[BaseMessage],  # Short-term history excluding SystemMessages and summary
        stored_summary: str,
        file_context: str = "",  # The extracted file content for current request
        followup_to_needed_info: bool = False,
        needed_info_from_prev: Optional[List[str]] = None,  # If coming from needs_info state
        invoke_config: Optional[Dict[str, Any]] = None
) -> Tuple[str, List[Dict[str, Any]], bool, List[str]]:
    """
    Runs the legal assistant agent with the given inputs and returns its processed output.
    Returns: (answer, citations, needs_more_info, needed_info)
    """
    if needed_info_from_prev is None:
        needed_info_from_prev = []

    set_uploaded_file_content(file_context)

    full_agent_history_for_input: List[BaseMessage] = []

    if stored_summary:
        full_agent_history_for_input.append(SystemMessage(content=f"Previous conversation summary: {stored_summary}"))

    # Add the current file context as a HumanMessage at the beginning of history
    if file_context.strip():
        full_agent_history_for_input.append(HumanMessage(
            content=f"CURRENT UPLOADED FILE CONTENT: {file_context.strip()}"
        ))

    if followup_to_needed_info and needed_info_from_prev:
        followup_instruction = (
            f"The user is following up on a request for more information. "
            f"Previously requested details: {', '.join(needed_info_from_prev)}. "
            "Prioritize gathering these specific details if still relevant, or provide a final answer if sufficient."
            # This could be part of the initial prompt template for the agent
        )
        full_agent_history_for_input.append(SystemMessage(content=followup_instruction))

    full_agent_history_for_input.extend(chat_history)

    agent_input_dict = {
        "input": user_prompt,
        "chat_history": full_agent_history_for_input,
        # `file_context` is managed by `set_uploaded_file_content`, not passed directly to agent `invoke`.
    }

    agent_output = await agent_executor.ainvoke(agent_input_dict, config=invoke_config)

    answer = agent_output.get('output', '').strip()
    citations: List[Dict[str, Any]] = []
    needs_more_info_flag = False
    needed_info_list: List[str] = []

    # Parse agent's output for specific signals
    used_rag_token = "[USED_RAG_CONTEXT]"
    needs_info_json_signal_prefix = '{"needs_more_info":'

    if used_rag_token in answer:
        answer = answer.replace(used_rag_token, "").strip()
        # The agent's intermediate steps would contain the calls to search_german_legal_documents.
        # To extract citations, we'd iterate through `agent_output['intermediate_steps']`.
        # For this iteration, we'll assume `process_chat` manages `potential_citations`
        # and this flag just signals to include them. (This is a simplification for now).
        # A more robust solution would be for the agent to return structured citations.
        pass  # Placeholder: `process_chat` will handle citations if this flag is present

    if answer.startswith(needs_info_json_signal_prefix):
        try:
            parsed_needs_info = json.loads(answer)
            if parsed_needs_info.get("needs_more_info") is True:
                needs_more_info_flag = True
                needed_info_list = parsed_needs_info.get("needed_info", [])
                answer = build_needs_more_info_answer()  # Use standard user-facing message
        except json.JSONDecodeError:
            pass

    # If the agent used search_german_legal_documents, we'd extract its output here for citations
    # This part requires inspecting `intermediate_steps`, which is more complex with the current agent setup.
    # and needs a custom parsing logic if the agent doesn't return structured citations.
    # For now, `process_chat` will manage. 

    return answer, citations, needs_more_info_flag, needed_info_list
