"""LangChain MCP client consumer with committed transcript logging."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from src.config import ROOT_DIR, settings
from src.guardrails.pii import mask_amounts_obj
from src.tools.logging_middleware import log_tool_call

TRANSCRIPT_PATH = ROOT_DIR / "logs" / "mcp_transcript.jsonl"


def _append_transcript(entry: dict[str, Any]) -> None:
    TRANSCRIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with TRANSCRIPT_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")


def _normalize_mcp_output(raw: Any) -> Any:
    """Unpack (content, artifact) tuples and text blocks from langchain-mcp-adapters."""
    if isinstance(raw, tuple) and len(raw) == 2:
        raw = raw[0]
    if isinstance(raw, list) and raw and isinstance(raw[0], dict) and "text" in raw[0]:
        text = raw[0]["text"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw
    return raw


def _wrap_mcp_tool(tool: BaseTool, agent_name: str = "mcp_caller") -> BaseTool:
    """Wrap an MCP BaseTool so every invocation logs masked data and enforces timeout."""
    orig_coroutine = tool.coroutine

    async def _logged_coroutine(**kwargs: Any) -> Any:
        ts = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()
        try:
            raw_result = await asyncio.wait_for(
                orig_coroutine(**kwargs),
                timeout=settings.llm_timeout_s,
            )
            parsed = _normalize_mcp_output(raw_result)
            latency_ms = (time.perf_counter() - t0) * 1000
            masked_args = mask_amounts_obj(kwargs)
            masked_resp = mask_amounts_obj(parsed)
            _append_transcript(
                {
                    "timestamp": ts,
                    "tool_name": tool.name,
                    "args": masked_args,
                    "response": masked_resp,
                    "status": "ok",
                }
            )
            log_tool_call(agent_name, tool.name, masked_args, masked_resp, latency_ms, "ok")
            return parsed
        except Exception as exc:
            latency_ms = (time.perf_counter() - t0) * 1000
            masked_args = mask_amounts_obj(kwargs)
            _append_transcript(
                {
                    "timestamp": ts,
                    "tool_name": tool.name,
                    "args": masked_args,
                    "response": {"error": str(exc)},
                    "status": "error",
                }
            )
            log_tool_call(
                agent_name,
                tool.name,
                masked_args,
                {"error": str(exc)},
                latency_ms,
                "error",
            )
            raise

    return StructuredTool(
        name=tool.name,
        description=tool.description,
        args_schema=tool.args_schema,
        coroutine=_logged_coroutine,
    )


def get_mcp_connections() -> dict[str, dict[str, Any]]:
    """Return stdio connection config for the local Collections MCP server."""
    return {
        "collections": {
            "command": sys.executable,
            "args": ["-m", "mcp_server.server"],
            "transport": "stdio",
        }
    }


async def load_mcp_tools_with_logging(agent_name: str = "mcp_caller") -> list[BaseTool]:
    """Load tools from CollectionsMCPServer via langchain-mcp-adapters and wrap with transcript logging."""
    client = MultiServerMCPClient(connections=get_mcp_connections(), handle_tool_errors=False)
    tools = await client.get_tools()
    return [_wrap_mcp_tool(t, agent_name=agent_name) for t in tools]


async def read_policy_thresholds_resource() -> dict[str, Any]:
    """Read the policy://thresholds MCP resource over stdio and log to transcript."""
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_server.server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.read_resource("policy://thresholds")
            data = json.loads(res.contents[0].text)
            _append_transcript(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "tool_name": "resource:policy://thresholds",
                    "args": {},
                    "response": data,
                    "status": "ok",
                }
            )
            return data
