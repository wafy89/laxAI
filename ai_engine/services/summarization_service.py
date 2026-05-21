"""Conversation summarization service to reduce token costs."""
import os

from langchain_core.messages import HumanMessage, BaseMessage
from langchain_openai import ChatOpenAI

from ai_engine.db.models import ConversationSummaryModel
from ai_engine.db.sqlite import SessionLocal, retry_on_lock

# LLM for summarization (can use cheaper model)
summary_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.3,  # Lower temp for more consistent summaries
    api_key=os.getenv("OPENAI_API_KEY")
)


async def generate_summary(messages: list[BaseMessage]) -> str:
    """
    Generate a summary of conversation messages.
    Pay once, reuse many times.
    """
    # Build conversation text
    conversation_text = ""
    for msg in messages:
        role = "User" if isinstance(msg, HumanMessage) else "Assistant"
        conversation_text += f"{role}: {msg.content}\n\n"

    # Create summarization prompt
    summary_prompt = f"""Summarize the conversation concisely in two sections.

Output format:
1) User Profile: All known facts about the user. Only include explicitly stated facts. Mark unknowns as "Unknown".
   - Jurisdiction/country/state
   - Immigration/residency status
   - Residence duration / key dates
   - Permit/visa type
   - Language certification level (e.g., A1..C2)
   - Integration courses/tests
   - Employment/income status
   - Key documents user has/does not have
   - Any other personal details relevant to the case

2) Exchange Log: Brief entries for each exchange in the conversation:
   - User asked: [what the user asked / topic of the query]
   - Response: [very short summary of what was answered]

Rules:
- Preserve factual details exactly when available.
- Do not invent facts.
- If a fact is not provided, mark it as Unknown.
- If newer user data conflicts with older data, keep the newest value.
- Keep the summary compact and scannable.
- IMPORTANT: If user asked about a file, include that in the exchange entry (e.g., "User asked about termination letter in an uploaded file").

Conversation:
{conversation_text}

Summary:"""

    # Get summary from LLM (one-time cost)
    response = summary_llm.invoke([HumanMessage(content=summary_prompt)])
    return response.content.strip()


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


@retry_on_lock()
def get_stored_summary(user_id: str) -> str:
    """Retrieve stored summary for user."""
    db = SessionLocal()
    try:
        summary = db.query(ConversationSummaryModel).filter(
            ConversationSummaryModel.user_id == user_id
        ).first()
        return summary.summary if summary else ""
    finally:
        db.close()
