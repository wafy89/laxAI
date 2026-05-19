from langchain_core.tools import BaseTool, tool


class FileContentTool:
    """
    A tool to manage access to the current conversation's uploaded file content.
    """
    def __init__(self, file_content: str = ""):
        self._file_content = file_content

    def get_uploaded_file_content(self) -> str:
        """
        Retrieves the content of the currently uploaded file for analysis.
        Use this tool if the user's question explicitly refers to a recently uploaded file
        and you need to examine its content to formulate an answer.
        Returns the extracted text content of the file or "No file uploaded in this session." if no file is present.
        """
        if not self._file_content:
            return "No file uploaded in this session."
        return self._file_content

    def update_file_content(self, new_content: str):
        """
        Updates the file content held by this tool instance for the current session.
        """
        self._file_content = new_content


_file_content_tool_state = FileContentTool()


def set_uploaded_file_content(new_content: str) -> None:
    _file_content_tool_state.update_file_content(new_content)


@tool()
def get_uploaded_file_content() -> str:
    """
    Retrieves the content of the currently uploaded file for analysis.
    Use this tool if the user's question explicitly refers to a recently uploaded file
    and you need to examine its content to formulate an answer.
    Returns the extracted text content of the file or "No file uploaded in this session." if no file is present.
    """
    return _file_content_tool_state.get_uploaded_file_content()


get_uploaded_file_content: BaseTool
