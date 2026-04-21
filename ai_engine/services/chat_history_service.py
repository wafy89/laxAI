import os
import uuid
from datetime import datetime

from langchain_community.chat_message_histories import SQLChatMessageHistory
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from sqlalchemy import create_engine

from backend.schemas.chat import ChatMessage

DATABASE_URL = os.getenv("AI_DATABASE_URL", "sqlite:///./ai.db")
print(DATABASE_URL)
# Create engine with proper SQLite settings for concurrent access
_engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    pool_pre_ping=True,
    pool_recycle=3600
)


def get_message_history(user_id: str) -> SQLChatMessageHistory:
    """Get or create SQL-backed chat message history for a user"""
    return SQLChatMessageHistory(
        session_id=user_id,
        connection=_engine,
        table_name="chat_history"
    )


def convert_to_schema_message(msg, user_id: str) -> ChatMessage:
    """Convert LangChain message to schema format"""
    role = "unknown"
    if isinstance(msg, HumanMessage):
        role = "user"
    elif isinstance(msg, AIMessage):
        role = "assistant"
    elif isinstance(msg, SystemMessage):
        role = "system"

    return ChatMessage(
        id=str(uuid.uuid4()),
        user_id=user_id,
        role=role,
        content=msg.content,
        created_at=datetime.utcnow()
    )


def get_user_chat_history(user_id: str) -> list[ChatMessage]:
    """Get user's complete chat history"""
    message_history = get_message_history(user_id)

    return [
        convert_to_schema_message(msg, user_id)
        for msg in message_history.messages
    ]
