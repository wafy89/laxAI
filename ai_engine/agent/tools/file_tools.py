from langchain_core.tools import BaseTool, tool

# Request-scoped flags, set per-agent-invocation from chat history
_file_uploaded_flag: bool = False
_file_content: str = ""


def set_file_uploaded_flag(val: bool) -> None:
    global _file_uploaded_flag
    _file_uploaded_flag = val


def has_file_uploaded_flag() -> bool:
    return _file_uploaded_flag


def set_file_content(content: str) -> None:
    global _file_content
    _file_content = content


def get_file_content() -> str:
    return _file_content if _file_content else "No file uploaded in this session."


@tool()
def get_uploaded_file_content_tool() -> str:
    """
    Retrieves the content of the currently uploaded file for analysis.
    Use this tool if the user's question refers to a recently uploaded file.
    Returns the extracted text content or a message if no file is present.
    """
    return get_file_content()


get_uploaded_file_content_tool: BaseTool
