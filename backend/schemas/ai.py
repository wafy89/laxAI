from typing import Optional

from pydantic import BaseModel, Field


class AIRequest(BaseModel):
    prompt: str


class Citation(BaseModel):
    source_file: str
    legal_unit: Optional[str] = None
    chunk_text: str


class AIResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    needs_more_info: bool = False
    needed_info: list[str] = Field(default_factory=list)
