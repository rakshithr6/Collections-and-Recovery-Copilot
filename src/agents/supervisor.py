"""Supervisor routing logic and loop-guard node."""

from __future__ import annotations

from src.config import settings
from src.state import CopilotState


def route_next(state: CopilotState) -> str:
    """Deterministic supervisor routing table (tested in tests/test_routing.py)."""
    if state.get("errors"):
        return "clarify_or_escalate"

    step_count = int(state.get("step_count", 0))
    if step_count >= settings.max_graph_steps:
        return "clarify_or_escalate"

    intent = state.get("intent", "")
    confidence = float(state.get("intent_confidence", 1.0))

    if intent in {"cross_customer_request", "prompt_injection"}:
        return "output_guard"
    if intent in {"ambiguous", "out_of_scope", "memory_recall"} or confidence < 0.5:
        return "clarify_or_escalate"

    if not state.get("segment"):
        return "segmentation_agent"
    if not state.get("retrieved_rules"):
        return "conduct_retrieval_agent"
    if not state.get("treatment"):
        return "treatment_agent"
    if not state.get("outreach_draft"):
        return "outreach_agent"

    if state.get("requires_approval") and state.get("approval_status", "pending") == "pending":
        return "approval_gate"

    return "output_guard"


async def supervisor_node(state: CopilotState) -> dict:
    """Advance step_count and record the next routing target."""
    next_node = route_next(state)
    return {
        "step_count": int(state.get("step_count", 0)) + 1,
        "next": next_node,
    }
