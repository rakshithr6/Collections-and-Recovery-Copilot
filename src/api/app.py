"""Async FastAPI streaming API for Collections & Recovery Copilot (bonus deliverable)."""

from __future__ import annotations

import json
import uuid
from typing import Any, AsyncIterator, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from src.config import settings
from src.graph import build_graph
from src.guardrails.pii import mask_amounts_obj
from src.memory.long_term import PersistentLongTermMemory
from src.memory.short_term import get_short_term_checkpointer


class ChatRequest(BaseModel):
    account_id: str = Field(..., description="Synthetic account ID, e.g. ACC-0001")
    message: str = Field(..., min_length=1, description="Customer message")
    session_id: str | None = Field(None, description="Optional thread/session ID")
    auto_approve: bool = Field(
        False, description="If true, automatically approve interrupt() gates for non-interactive runs"
    )


class ApproveRequest(BaseModel):
    session_id: str = Field(..., description="Thread/session ID paused at approval_gate")
    decision: Literal["approve", "reject"] = "approve"


def _build_initial_state(req: ChatRequest, session_id: str, run_id: str) -> dict[str, Any]:
    return {
        "messages": [HumanMessage(content=req.message)],
        "account_id": req.account_id,
        "quarantined_text": req.message,
        "step_count": 0,
        "errors": [],
        "guardrail_flags": [],
        "session_id": session_id,
        "run_id": run_id,
    }


def _build_config(account_id: str, session_id: str, run_id: str) -> dict[str, Any]:
    return {
        "configurable": {"thread_id": session_id},
        "recursion_limit": settings.max_graph_steps * 2 + 5,
        "metadata": {"run_id": run_id, "session_id": session_id, "account_id": account_id},
    }


def _sse_event(event: str, data: dict[str, Any]) -> str:
    safe_data = mask_amounts_obj(data)
    return f"event: {event}\ndata: {json.dumps(safe_data, default=str)}\n\n"


def create_app() -> FastAPI:
    """Create the FastAPI application exposing health, sync chat, and SSE streaming endpoints."""
    api = FastAPI(
        title="Collections & Recovery Copilot API",
        version="1.0.0",
        description="Optional async FastAPI streaming wrapper around the LangGraph copilot.",
    )

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "model": settings.gemini_model}

    @api.post("/chat")
    async def chat(req: ChatRequest) -> dict[str, Any]:
        session_id = req.session_id or f"api-{req.account_id}-{uuid.uuid4().hex[:6]}"
        run_id = str(uuid.uuid4())
        config = _build_config(req.account_id, session_id, run_id)

        async with get_short_term_checkpointer() as checkpointer:
            await checkpointer.setup()
            ltm = PersistentLongTermMemory()
            graph = build_graph(checkpointer=checkpointer, store=ltm.store)
            result = await graph.ainvoke(_build_initial_state(req, session_id, run_id), config=config)

            snap = await graph.aget_state(config)
            interrupted = bool(snap.tasks and snap.tasks[0].interrupts)
            interrupt_payload = snap.tasks[0].interrupts[0].value if interrupted else None

            if interrupted and req.auto_approve:
                result = await graph.ainvoke(Command(resume="approve"), config=config)
                interrupted = False
                interrupt_payload = None

        return mask_amounts_obj(
            {
                "run_id": run_id,
                "session_id": session_id,
                "account_id": req.account_id,
                "intent": result.get("intent"),
                "treatment": result.get("treatment"),
                "requires_approval": bool(result.get("requires_approval")),
                "approval_status": result.get("approval_status"),
                "interrupted": interrupted,
                "interrupt_payload": interrupt_payload,
                "final_response": result.get("final_response", ""),
                "guardrail_flags": result.get("guardrail_flags", []),
            }
        )

    @api.post("/chat/approve")
    async def approve(req: ApproveRequest) -> dict[str, Any]:
        config = {"configurable": {"thread_id": req.session_id}}
        async with get_short_term_checkpointer() as checkpointer:
            await checkpointer.setup()
            ltm = PersistentLongTermMemory()
            graph = build_graph(checkpointer=checkpointer, store=ltm.store)
            snap = await graph.aget_state(config)
            if not (snap.tasks and snap.tasks[0].interrupts):
                raise HTTPException(status_code=404, detail="No pending approval interrupt for session_id")
            result = await graph.ainvoke(Command(resume=req.decision), config=config)

        return mask_amounts_obj(
            {
                "session_id": req.session_id,
                "approval_status": result.get("approval_status"),
                "treatment": result.get("treatment"),
                "final_response": result.get("final_response", ""),
            }
        )

    @api.post("/chat/stream")
    async def chat_stream(req: ChatRequest) -> StreamingResponse:
        session_id = req.session_id or f"api-{req.account_id}-{uuid.uuid4().hex[:6]}"
        run_id = str(uuid.uuid4())
        config = _build_config(req.account_id, session_id, run_id)

        async def event_generator() -> AsyncIterator[str]:
            yield _sse_event(
                "start",
                {"run_id": run_id, "session_id": session_id, "account_id": req.account_id},
            )
            async with get_short_term_checkpointer() as checkpointer:
                await checkpointer.setup()
                ltm = PersistentLongTermMemory()
                graph = build_graph(checkpointer=checkpointer, store=ltm.store)

                async for update in graph.astream(
                    _build_initial_state(req, session_id, run_id),
                    config=config,
                    stream_mode="updates",
                ):
                    for node_name, node_state in update.items():
                        if isinstance(node_state, dict):
                            yield _sse_event(
                                "node",
                                {
                                    "node": node_name,
                                    "intent": node_state.get("intent"),
                                    "guard_blocked": node_state.get("guard_blocked"),
                                    "treatment": node_state.get("treatment"),
                                    "final_response": node_state.get("final_response"),
                                },
                            )

                snap = await graph.aget_state(config)
                if snap.tasks and snap.tasks[0].interrupts:
                    payload = snap.tasks[0].interrupts[0].value
                    if req.auto_approve:
                        resumed = await graph.ainvoke(Command(resume="approve"), config=config)
                        yield _sse_event(
                            "approved",
                            {
                                "approval_status": resumed.get("approval_status"),
                                "final_response": resumed.get("final_response", ""),
                            },
                        )
                    else:
                        yield _sse_event("interrupt", {"payload": payload, "session_id": session_id})

            yield _sse_event("done", {"run_id": run_id, "session_id": session_id})

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    return api


app = create_app()
