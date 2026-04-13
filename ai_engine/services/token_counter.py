"""Token counting utility for managing context window limits."""
import tiktoken
from langchain_core.messages import BaseMessage

# Model-specific token limits
MAX_TOKENS = 200  # Low threshold to force summarization quickly for testing

# Initialize tokenizer for gpt-4o-mini (uses cl100k_base encoding)
ENCODING = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Count tokens in a text string."""
    return len(ENCODING.encode(text))


def count_message_tokens(message: BaseMessage) -> int:
    """Count tokens in a single message."""
    return count_tokens(message.content)


def count_messages_tokens(messages: list[BaseMessage]) -> int:
    """Count total tokens in a list of messages."""
    return sum(count_message_tokens(msg) for msg in messages)


def should_summarize(messages: list[BaseMessage]) -> bool:
    """Check if messages exceed token threshold and need summarization."""
    return count_messages_tokens(messages) > MAX_TOKENS


def split_messages_for_summarization(messages: list[BaseMessage], keep_recent: int = 4):
    """
    Split messages into two groups:
    - to_summarize: Older messages to be summarized
    - to_keep: Recent messages to keep verbatim
    """
    if len(messages) <= keep_recent:
        return [], messages

    to_summarize = messages[:-keep_recent]
    to_keep = messages[-keep_recent:]
    return to_summarize, to_keep
