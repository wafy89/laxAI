import contextvars

from langchain_core.tools import BaseTool, tool

# Request-scoped context vars — safe for concurrent requests (asyncio/threads)
_file_uploaded_flag: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "file_uploaded_flag", default=False
)
_file_content: contextvars.ContextVar[str] = contextvars.ContextVar(
    "file_content", default=""
)


def set_file_uploaded_flag(val: bool) -> None:
    _file_uploaded_flag.set(val)


def has_file_uploaded_flag() -> bool:
    return _file_uploaded_flag.get()


def set_file_content(content: str) -> None:
    _file_content.set(content)


def get_file_content() -> str:
    content = _file_content.get()
    return content if content else "No file uploaded in this session."


@tool()
def get_uploaded_file_content_tool() -> str:
    """
    Retrieves the content of the currently uploaded file for analysis.
    Use this tool if the user's question refers to a recently uploaded file.
    Returns the extracted text content or a message if no file is present.
    """
    return get_file_content()


get_uploaded_file_content_tool: BaseTool
