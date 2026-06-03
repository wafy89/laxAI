from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from backend.schemas.ai import Citation


class ChatMessageBase(BaseModel):
    role: str
    content: str


class ChatMessage(ChatMessageBase):
    id: str
    user_id: str
    created_at: datetime
    file_content: str | None = None
    citations: list[Citation] = []

    class Config:
        from_attributes = True


class ChatHistory(BaseModel):
    messages: list[ChatMessage]


class ChatSessionResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    is_private: bool = False

    class Config:
        from_attributes = True


class CreateSessionRequest(BaseModel):
    title: Optional[str] = None


class UpdateSessionRequest(BaseModel):
    title: str


class FactResponse(BaseModel):
    id: str
    category: str
    label: str
    content: str


class FactUpdateRequest(BaseModel):
    category: str = "profile"
    label: str
    content: str


class SessionExclusionsRequest(BaseModel):
    fact_ids: list[str]
