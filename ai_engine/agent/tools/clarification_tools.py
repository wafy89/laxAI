import json
from langchain_core.tools import BaseTool, tool
# سنعيد استخدام الدوال من ai_engine/services/ai_service.py
from ai_engine.services.ai_service import refine_needed_info_questions


@tool()
def ask_for_clarifying_information(questions_json_list: str, user_prompt: str = "") -> str:
    """
    Determines if crucial information is missing from the user's prompt or context to provide an accurate answer.
    Input must be a JSON list of direct, concise questions that need to be asked to the user.
    The tool will refine these questions to be concrete and measurable, and signal to the system that more info is needed.
    Example JSON input: '["What is the exact date?", "Which specific document are you referring to?"]'
    Always call this tool if you identify that key details are missing to give a comprehensive legal advice.
    Returns a JSON string indicating needs_more_info and a list of refined questions.
    """
    try:
        needed_questions = json.loads(questions_json_list)
        if not isinstance(needed_questions, list) or not all(isinstance(q, str) for q in needed_questions):
            return "Error: Input to ask_for_clarifying_information must be a JSON list of strings. Please provide valid JSON."
        
        # The user_prompt might be passed as an argument by the agent's thought process
        # or obtained from the agent's internal context.
        # For now, if empty, we assume the agent should provide it.
        # We'll refine the prompt to ensure the agent passes `user_prompt` if this tool is called.
        refined_questions = refine_needed_info_questions(user_prompt or "N/A", needed_questions)
        
        return json.dumps({"needs_more_info": True, "needed_info": refined_questions}, ensure_ascii=False)
    except json.JSONDecodeError:
        return "Error: Invalid JSON format for questions_json_list. Please ensure it's a valid JSON array of strings."


ask_for_clarifying_information: BaseTool
