"""AI Chat service with intelligent context management via summarization."""
import os

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI

from ai_engine.services.chat_history_service import get_message_history
from ai_engine.services.summarization_service import (
    generate_summary,
    get_or_create_summary,
    update_summary,
    get_stored_summary
)
from ai_engine.services.token_counter import (
    should_summarize,
    split_messages_for_summarization,
    count_messages_tokens
)

# Main LLM for responses
llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.7,
    api_key=os.getenv("OPENAI_API_KEY")
)

# Constants
MAX_RECENT_MESSAGES = 4  # Keep last N messages verbatim


async def build_context_messages(user_id: str) -> list:
    """
    Build optimized context for LLM:
    - Use stored summary for old context (cheap)
    - Keep recent messages verbatim (accurate)
    """
    message_history = get_message_history(user_id)
    all_messages = message_history.messages

    if not all_messages:
        return []

    # Check if we need to summarize
    if should_summarize(all_messages):
        print(f"\n[SUMMARIZATION TRIGGERED] User: {user_id}")
        print(f"  Total messages: {len(all_messages)}")
        print(f"  Total tokens: {count_messages_tokens(all_messages)}")

        # Split: old messages to summarize, recent to keep
        to_summarize, to_keep = split_messages_for_summarization(
            all_messages,
            keep_recent=MAX_RECENT_MESSAGES
        )

        print(f"  Messages to summarize: {len(to_summarize)}")
        print(f"  Recent messages to keep: {len(to_keep)}")

        # Get existing summary
        stored_summary = get_stored_summary(user_id)

        if stored_summary:
            print(f"  Existing summary: {stored_summary[:100]}...")
        else:
            print(f"  No existing summary")

        # If there are new messages to summarize, update the summary
        if to_summarize:
            # Combine old summary with new messages
            context_to_summarize = []
            if stored_summary:
                context_to_summarize.append(
                    SystemMessage(content=f"Previous context: {stored_summary}")
                )
            context_to_summarize.extend(to_summarize)

            # Generate new summary (one-time cost)
            new_summary = await generate_summary(context_to_summarize)

            print(f"  New summary generated: {new_summary[:100]}...")

            # Get last message ID for tracking
            last_msg_id = to_summarize[-1].id if hasattr(to_summarize[-1], 'id') else None

            # Save to database for future reuse
            update_summary(user_id, new_summary, str(last_msg_id))
            stored_summary = new_summary

        # Build final context: [Summary as System] + [Recent messages]
        context_messages = []
        if stored_summary:
            context_messages.append(
                SystemMessage(
                    content=f"You are a helpful AI assistant. Previous conversation context: {stored_summary}"
                )
            )
        else:
            context_messages.append(
                SystemMessage(content="You are a helpful AI assistant. Be concise and helpful.")
            )

        # Add recent messages (skip system if it was first)
        recent_messages = [m for m in to_keep if not isinstance(m, SystemMessage)]
        context_messages.extend(recent_messages)

        print(f"  Final context: 1 summary + {len(recent_messages)} recent messages\n")

        return context_messages
    else:
        # Under token limit, use all messages as-is
        print(
            f"\n[NO SUMMARIZATION NEEDED] User: {user_id} - {len(all_messages)} messages, {count_messages_tokens(all_messages)} tokens\n")
        return all_messages


async def process_chat(user_id: str, prompt: str) -> str:
    """
    Process chat with smart context management:
    1. Full history saved to SQL (for display)
    2. Summarized context sent to LLM (for cost savings)
    """
    # Get message history
    message_history = get_message_history(user_id)

    # Initialize summary record if needed
    get_or_create_summary(user_id)

    # Initialize system message if completely new conversation
    if not message_history.messages:
        message_history.add_message(
            SystemMessage(content="You are a helpful AI assistant. Be concise and helpful.")
        )

    # Add user message to history (permanent storage)
    message_history.add_user_message(prompt.strip())

    # Build optimized context (with summarization if needed)
    context_messages = await build_context_messages(user_id)

    # Debug: log token savings
    original_tokens = count_messages_tokens(message_history.messages)
    context_tokens = count_messages_tokens(context_messages)
    print(
        f"[Token Savings] Original: {original_tokens}, Sent to LLM: {context_tokens}, Saved: {original_tokens - context_tokens}")

    # Get AI response with optimized context
    response = llm.invoke(context_messages)
    response_text = response.content

    # Save AI response to history (permanent storage)
    message_history.add_ai_message(response_text)

    return response_text


def is_ai_configured() -> bool:
    """Check if AI service is properly configured"""
    return bool(os.getenv("OPENAI_API_KEY"))
