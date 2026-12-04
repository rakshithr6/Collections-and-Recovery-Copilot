"""COMPRESS strategy: trim and condense long conversation histories."""

from __future__ import annotations

from langchain_core.messages import BaseMessage


def compress_messages(messages: list[BaseMessage], keep_last: int = 6) -> list[BaseMessage]:
    """Keep only the most recent messages when history grows beyond keep_last."""
    if len(messages) <= keep_last:
        return list(messages)
    return list(messages[-keep_last:])
