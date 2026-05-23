"""AI database models (conversation summaries, chat metadata)."""
from sqlalchemy import Column, String, DateTime, Text
from datetime import datetime
import uuid

from ai_engine.db.sqlite import Base


class ConversationSummaryModel(Base):
    """Conversation summary for context management."""
    __tablename__ = "conversation_summaries"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, nullable=False, unique=True, index=True)
    summary = Column(Text, nullable=False, default="")
    last_message_id = Column(String, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
