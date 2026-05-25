from typing import Optional

from pydantic import BaseModel, Field


class AIRequest(BaseModel):
    prompt: str


class Citation(BaseModel):
    source_file: str
    file_id: str = ""
    download_url: Optional[str] = None
    legal_unit: Optional[str] = None
    chunk_text: str
    page_number: Optional[int] = None


class AIResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    needs_more_info: bool = False
    needed_info: list[str] = Field(default_factory=list)
