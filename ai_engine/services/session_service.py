"""Session management service."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import desc

from ai_engine.db.sqlite import SessionLocal
from ai_engine.db.models import ChatSessionModel


def create_session(user_id: str, title: str = "New Chat") -> ChatSessionModel:
    """Create a new chat session."""
    with SessionLocal() as db:
        session = ChatSessionModel(
            id=str(uuid.uuid4()),
            user_id=user_id,
            title=title,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session


def get_user_sessions(user_id: str) -> list[ChatSessionModel]:
    """Get all sessions for a user, ordered by most recent."""
    with SessionLocal() as db:
        return (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.user_id == user_id)
            .order_by(desc(ChatSessionModel.updated_at))
            .all()
        )


def get_session(session_id: str) -> Optional[ChatSessionModel]:
    """Get a single session by ID."""
    with SessionLocal() as db:
        return (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id)
            .first()
        )


def update_session_title(session_id: str, title: str) -> Optional[ChatSessionModel]:
    """Update session title."""
    with SessionLocal() as db:
        session = (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id)
            .first()
        )
        if not session:
            return None
        session.title = title
        session.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(session)
        return session


def touch_session(session_id: str) -> None:
    """Update the session's updated_at timestamp (called on each message)."""
    with SessionLocal() as db:
        session = (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id)
            .first()
        )
        if session:
            session.updated_at = datetime.utcnow()
            db.commit()


def delete_session(session_id: str) -> bool:
    """Delete a session and its chat history."""
    from langchain_community.chat_message_histories import SQLChatMessageHistory
    from ai_engine.db.sqlite import engine as _engine

    # Delete LangChain-managed chat history
    try:
        history = SQLChatMessageHistory(
            session_id=session_id,
            connection=_engine,
            table_name="chat_history"
        )
        history.clear()
    except Exception:
        pass

    with SessionLocal() as db:
        session = (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id)
            .first()
        )
        if not session:
            return False
        db.delete(session)
        db.commit()
        return True


def ensure_default_session(user_id: str) -> ChatSessionModel:
    """Get the most recent session, or create a default 'General' one."""
    sessions = get_user_sessions(user_id)
    if sessions:
        return sessions[0]
    return create_session(user_id, "General")


def auto_title_session(session_id: str, user_prompt: str) -> None:
    """Auto-title a session from the user's first message if title is still default."""
    with SessionLocal() as db:
        session = (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id)
            .first()
        )
        if not session or session.title != "New Chat":
            return
        title = user_prompt.strip().split("\n")[0][:60]
        if title:
            session.title = title
            db.commit()
