"""AI database models (chat sessions, conversation summaries, user facts)."""
from sqlalchemy import Column, String, DateTime, Text, Boolean, UniqueConstraint
from datetime import datetime
import uuid

from ai_engine.db.sqlite import Base


class ChatSessionModel(Base):
    """Chat session for grouping messages into conversations."""
    __tablename__ = "chat_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False, default="New Chat")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_private = Column(Boolean, default=False, nullable=False)


class ConversationSummaryModel(Base):
    """Conversation summary for context management."""
    __tablename__ = "conversation_summaries"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, nullable=False, unique=True, index=True)
    summary = Column(Text, nullable=False, default="")
    last_message_id = Column(String, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UserFact(Base):
    """Structured user facts extracted from conversations."""
    __tablename__ = "user_facts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, nullable=False, index=True)
    session_id = Column(String, nullable=True, index=True)
    category = Column(String, nullable=False, default="profile")
    label = Column(Text, nullable=False)
    content = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("user_id", "label", name="uq_user_fact_label"),
    )


class SessionFactExclusion(Base):
    """Facts excluded from LLM context per session."""
    __tablename__ = "session_fact_exclusions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    session_id = Column(String, nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    fact_id = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("session_id", "fact_id", name="uq_session_fact_exclusion"),
    )
