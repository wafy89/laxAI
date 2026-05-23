from pydantic import BaseModel
from datetime import datetime


class ChatMessageBase(BaseModel):
    role: str
    content: str


class ChatMessage(ChatMessageBase):
    id: str
    user_id: str
    created_at: datetime
    file_content: str | None = None

    class Config:
        from_attributes = True


class ChatHistory(BaseModel):
    messages: list[ChatMessage]
