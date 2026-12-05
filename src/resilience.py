"""Async LLM & tool resilience helpers (timeouts, retries, graceful degradation)."""

from __future__ import annotations

import asyncio
from typing import Any

from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential

from src.config import settings
from src.observability.audit import record_audit_event


async def safe_ainvoke(
    runnable: Any,
    messages: Any,
    *,
    actor: str,
    account_id: str = "",
    run_id: str = "",
) -> tuple[Any | None, str | None]:
    """Invoke an async LLM runnable with timeout + exponential backoff.

    Returns (result, None) on success, or (None, error_message) after retries exhaust.
    """
    attempts = max(1, settings.llm_max_retries + 1)
    try:
        async for attempt in AsyncRetrying(
            wait=wait_exponential(min=1, max=8),
            stop=stop_after_attempt(attempts),
            reraise=True,
        ):
            with attempt:
                res = await asyncio.wait_for(
                    runnable.ainvoke(messages),
                    timeout=settings.llm_timeout_s,
                )
                return res, None
    except Exception as exc:
        err = f"{actor} failed after {attempts} attempts: {type(exc).__name__}: {exc}"
        record_audit_event(
            actor=actor,
            action="llm_failure",
            decision="escalate:resilience_fallback",
            run_id=run_id,
            account_id=account_id,
            metadata={"error": str(exc)[:300]},
        )
        return None, err
    return None, f"{actor} failed"
