"""Loop and recursion-limit guard tests."""

from __future__ import annotations

import pytest
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph

from src.agents.supervisor import route_next
from src.config import settings
from src.graph import clarify_or_escalate_node
from src.state import CopilotState


@pytest.mark.asyncio
async def test_step_count_halts_runaway_loop():
    """Verify supervisor step_count guard forces exit to clarify_or_escalate."""
    state: CopilotState = {
        "intent": "collections_action",
        "intent_confidence": 0.95,
        "step_count": settings.max_graph_steps,
    }
    assert route_next(state) == "clarify_or_escalate"
    out = await clarify_or_escalate_node(state)
    assert "maximum supervisor steps reached" in out["final_response"].lower()


@pytest.mark.asyncio
async def test_langgraph_recursion_limit_stops_unbounded_cycle():
    """Verify LangGraph recursion_limit raises GraphRecursionError rather than hanging."""
    async def loop_node(state: CopilotState) -> dict:
        return {"step_count": int(state.get("step_count", 0)) + 1}

    wf = StateGraph(CopilotState)
    wf.add_node("loop", loop_node)
    wf.add_edge(START, "loop")
    wf.add_edge("loop", "loop")
    g = wf.compile()

    with pytest.raises(GraphRecursionError):
        await g.ainvoke({"step_count": 0}, config={"recursion_limit": 5})
