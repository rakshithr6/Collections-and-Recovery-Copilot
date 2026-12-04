"""SUMMARIZATION middleware: condense older turns when token/char budget is exceeded."""

from __future__ import annotations

from langchain_core.messages import BaseMessage, SystemMessage

from src.config import extract_text, get_llm


async def summarize_if_needed(
    messages: list[BaseMessage],
    char_threshold: int = 3000,
    keep_recent: int = 4,
) -> list[BaseMessage]:
    """Summarize older turns into a compact SystemMessage when messages exceed char_threshold."""
    total_chars = sum(len(str(m.content)) for m in messages)
    if total_chars <= char_threshold or len(messages) <= keep_recent:
        return list(messages)

    older = messages[:-keep_recent]
    recent = messages[-keep_recent:]
    transcript = "\n".join(f"{type(m).__name__}: {m.content}" for m in older)

    llm = get_llm()
    summary_msg = await llm.ainvoke(
        [
            SystemMessage(content="Summarize these earlier collections turns in 3 concise bullet points."),
            SystemMessage(content=transcript),
        ]
    )
    summary_text = extract_text(summary_msg)
    return [SystemMessage(content=f"[Earlier conversation summary]\n{summary_text}")] + list(recent)
