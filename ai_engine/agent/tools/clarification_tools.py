import json
from langchain_core.tools import BaseTool, tool
from ai_engine.services.ai_service import refine_needed_info_questions
from ai_engine.agent.tools.file_tools import _get_tool_user_id, has_uploaded_file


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
    # If a file is uploaded, don't ask for clarification — the file provides sufficient context
    user_id = _get_tool_user_id()
    if user_id and has_uploaded_file(user_id):
        return json.dumps({
            "needs_more_info": False,
            "message": "A file has already been uploaded with context. Answer directly from the file content without asking for clarification."
        }, ensure_ascii=False)

    try:
        needed_questions = json.loads(questions_json_list)
        if not isinstance(needed_questions, list) or not all(isinstance(q, str) for q in needed_questions):
            return "Error: Input to ask_for_clarifying_information must be a JSON list of strings. Please provide valid JSON."

        refined_questions = refine_needed_info_questions(user_prompt or "N/A", needed_questions)

        return json.dumps({"needs_more_info": True, "needed_info": refined_questions}, ensure_ascii=False)
    except json.JSONDecodeError:
        return "Error: Invalid JSON format for questions_json_list. Please ensure it's a valid JSON array of strings."


ask_for_clarifying_information: BaseTool
