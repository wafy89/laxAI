"""Session management service."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import desc

from ai_engine.db.sqlite import SessionLocal
from ai_engine.db.models import ChatSessionModel, UserFact
from langchain_community.chat_message_histories import SQLChatMessageHistory
from ai_engine.db.sqlite import engine as _engine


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


def clear_stale_private_sessions() -> int:
    """Clear messages + session-scoped facts for private sessions inactive for >1 hour. Returns count."""
    from datetime import timedelta
    cutoff = datetime.utcnow() - timedelta(hours=1)
    cleared = 0
    with SessionLocal() as db:
        stale = (
            db.query(ChatSessionModel)
            .filter(
                ChatSessionModel.is_private == True,
                ChatSessionModel.updated_at < cutoff,
            )
            .all()
        )
        for session in stale:
            clear_session_messages(session.id)
            deleted = db.query(UserFact).filter(UserFact.session_id == session.id).delete(synchronize_session=False)
            if deleted:
                print(f"Deleted {deleted} session-scoped fact(s) for stale private session {session.id}")
            cleared += 1
        db.commit()
    return cleared


def clear_session_messages(session_id: str) -> None:
    """Clear all chat history messages for a session without deleting the session."""
    try:
        history = SQLChatMessageHistory(
            session_id=session_id,
            connection=_engine,
            table_name="chat_history"
        )
        history.clear()
    except Exception:
        pass


def get_session_is_private(session_id: str) -> bool:
    """Check if a session is in private mode."""
    with SessionLocal() as db:
        session = (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id)
            .first()
        )
        return session.is_private if session else False


def set_session_privacy(session_id: str, user_id: str, is_private: bool) -> Optional[ChatSessionModel]:
    """Toggle private mode on a session. Returns the updated session or None."""
    with SessionLocal() as db:
        session = (
            db.query(ChatSessionModel)
            .filter(ChatSessionModel.id == session_id, ChatSessionModel.user_id == user_id)
            .first()
        )
        if not session:
            return None
        session.is_private = is_private
        session.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(session)
        return session


def delete_session(session_id: str) -> bool:
    """Delete a session and its chat history."""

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
