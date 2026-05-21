from langchain_core.tools import BaseTool, tool

# Session-scoped file content store (keyed by user_id)
_session_files: dict[str, str] = {}


def set_uploaded_file_content(user_id: str, content: str) -> None:
    """Store file content for a specific user session."""
    if content.strip():
        _session_files[user_id] = content.strip()
    elif user_id in _session_files:
        del _session_files[user_id]


def get_uploaded_file_content(user_id: str = "") -> str:
    """Retrieve file content for a specific user session."""
    if user_id and user_id in _session_files:
        return _session_files[user_id]
    return "No file uploaded in this session."


def has_uploaded_file(user_id: str) -> bool:
    return user_id in _session_files


def clear_uploaded_file(user_id: str) -> None:
    _session_files.pop(user_id, None)


@tool()
def get_uploaded_file_content_tool(user_id: str = "") -> str:
    """
    Retrieves the content of the currently uploaded file for analysis.
    Use this tool if the user's question refers to a recently uploaded file.
    Returns the extracted text content or a message if no file is present.
    """
    return get_uploaded_file_content(user_id)


get_uploaded_file_content_tool: BaseTool
