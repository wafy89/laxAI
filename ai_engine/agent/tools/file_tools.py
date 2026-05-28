from langchain_core.tools import BaseTool, tool

# Session-scoped file content store (keyed by user_id)
_session_files: dict[str, str] = {}

# Tracks the current request's user_id so the tool can look up the file
# without requiring the LLM to supply it. Set before each agent invocation.
_current_user_id: str = ""


def set_uploaded_file_content(user_id: str, content: str) -> None:
    """Store or update file content for a specific user session.
    Only stores non-empty content. Does NOT clear existing content
    when called without a file — so follow-up messages retain access.
    """
    if content.strip():
        _session_files[user_id] = content.strip()


def get_uploaded_file_content(user_id: str = "") -> str:
    """Retrieve file content for a specific user session."""
    if user_id and user_id in _session_files:
        return _session_files[user_id]
    return "No file uploaded in this session."


def has_uploaded_file(user_id: str) -> bool:
    return user_id in _session_files


def _set_tool_user_id(user_id: str) -> None:
    """Set the current request's user_id for the file content tool."""
    global _current_user_id
    _current_user_id = user_id


def _get_tool_user_id() -> str:
    """Get the current request's user_id."""
    return _current_user_id


@tool()
def get_uploaded_file_content_tool() -> str:
    """
    Retrieves the content of the currently uploaded file for analysis.
    Use this tool if the user's question refers to a recently uploaded file.
    Returns the extracted text content or a message if no file is present.
    """
    return get_uploaded_file_content(_current_user_id)


get_uploaded_file_content_tool: BaseTool
