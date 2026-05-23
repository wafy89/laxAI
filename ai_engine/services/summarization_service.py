"""Conversation summarization service to reduce token costs."""

from ai_engine.db.models import ConversationSummaryModel
from ai_engine.db.sqlite import SessionLocal, retry_on_lock


@retry_on_lock()
def get_or_create_summary(user_id: str) -> ConversationSummaryModel:
    """Get existing summary or create empty one for user."""
    db = SessionLocal()
    try:
        summary = db.query(ConversationSummaryModel).filter(
            ConversationSummaryModel.user_id == user_id
        ).first()

        if not summary:
            summary = ConversationSummaryModel(
                user_id=user_id,
                summary="",
                last_message_id=None
            )
            db.add(summary)
            db.commit()
            db.refresh(summary)

        return summary
    finally:
        db.close()


@retry_on_lock()
def update_summary(user_id: str, new_summary: str, last_message_id: str):
    """Update stored summary for user."""
    db = SessionLocal()
    try:
        summary = db.query(ConversationSummaryModel).filter(
            ConversationSummaryModel.user_id == user_id
        ).first()

        if summary:
            summary.summary = new_summary
            summary.last_message_id = last_message_id
            db.commit()
    finally:
        db.close()
