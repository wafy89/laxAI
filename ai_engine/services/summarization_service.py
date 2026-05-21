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
    summary_prompt = f"""Summarize the following conversation concisely.
Keep only facts needed to continue legal assistance.

Output format:
1) Case Context: short bullets of legal issue and timeline.
2) User Legal Profile (known facts only):
   - Jurisdiction/country/state
   - Immigration/residency status
   - Residence duration / key dates
   - Permit/visa type
   - Language certification level (e.g., A1..C2) if provided
   - Integration courses/tests if provided
   - Employment/income status if relevant
   - Key documents user has/does not have
3) Open Gaps: missing facts still needed for accurate legal advice.
4) Decisions/Advice Given: key recommendations already provided.
5) File Context Pattern: if user asked about a file (e.g., "what is this file about?", "what should I do?"), record the 
pattern and file type.

Rules:
- Preserve factual details exactly when available.
- Do not invent facts.
- If a fact is not provided, mark it as Unknown.
- If newer user data conflicts with older data, keep the newest value.
- Keep the summary compact and scannable.
- IMPORTANT: If user asked about a file, explicitly note this pattern (e.g., "User asked about termination letter attached in a file", "User asked about Python code in a file")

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
