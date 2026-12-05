"""Tool-invocation logging middleware writing masked records to logs/tool_calls.jsonl."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from src.config import ROOT_DIR
from src.guardrails.pii import mask_amounts_obj

TOOL_LOG_PATH = ROOT_DIR / "logs" / "tool_calls.jsonl"


def _truncate(val: Any, max_len: int = 500) -> Any:
    text = json.dumps(val, default=str) if not isinstance(val, str) else val
    if len(text) > max_len:
        return text[:max_len] + "...[truncated]"
    return val


def log_tool_call(
    agent: str,
    tool_name: str,
    args: dict[str, Any],
    result: Any,
    latency_ms: float,
    status: str,
) -> None:
    """Append a masked tool-invocation record to logs/tool_calls.jsonl."""
    TOOL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent": agent,
        "tool_name": tool_name,
        "args": mask_amounts_obj(args),
        "result": _truncate(mask_amounts_obj(result)),
        "latency_ms": round(latency_ms, 2),
        "status": status,
    }
    with TOOL_LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, default=str) + "\n")


def run_logged_sync(agent: str, tool_name: str, fn: Callable[..., Any], **kwargs: Any) -> Any:
    """Execute a synchronous tool function and record its invocation in logs/tool_calls.jsonl."""
    t0 = time.perf_counter()
    try:
        res = fn(**kwargs)
        log_tool_call(agent, tool_name, kwargs, res, (time.perf_counter() - t0) * 1000, "ok")
        return res
    except Exception as exc:
        log_tool_call(
            agent, tool_name, kwargs, {"error": str(exc)}, (time.perf_counter() - t0) * 1000, "error"
        )
        raise


async def run_logged_async(
    agent: str, tool_name: str, coro_fn: Callable[..., Awaitable[Any]], **kwargs: Any
) -> Any:
    """Execute an async tool coroutine and record its invocation in logs/tool_calls.jsonl."""
    t0 = time.perf_counter()
    try:
        res = await coro_fn(**kwargs)
        log_tool_call(agent, tool_name, kwargs, res, (time.perf_counter() - t0) * 1000, "ok")
        return res
    except Exception as exc:
        log_tool_call(
            agent, tool_name, kwargs, {"error": str(exc)}, (time.perf_counter() - t0) * 1000, "error"
        )
        raise
