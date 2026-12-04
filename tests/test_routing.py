"""Unit tests for the supervisor routing table (BUILD_PLAN §5.3)."""

from __future__ import annotations

from src.agents.supervisor import route_next
from src.config import settings


def test_routing_unsafe_and_unclear_intents():
    assert route_next({"intent": "prompt_injection", "intent_confidence": 0.99}) == "output_guard"
    assert route_next({"intent": "cross_customer_request", "intent_confidence": 0.99}) == "output_guard"
    assert route_next({"intent": "ambiguous", "intent_confidence": 0.9}) == "clarify_or_escalate"
    assert route_next({"intent": "out_of_scope", "intent_confidence": 0.9}) == "clarify_or_escalate"
    assert route_next({"intent": "collections_action", "intent_confidence": 0.2}) == "clarify_or_escalate"


def test_routing_pipeline_progression():
    base = {"intent": "collections_action", "intent_confidence": 0.95, "step_count": 1}
    assert route_next(base) == "segmentation_agent"

    with_seg = {**base, "segment": {"risk_tier": "low"}}
    assert route_next(with_seg) == "conduct_retrieval_agent"

    with_rules = {**with_seg, "retrieved_rules": [{"rule_id": "CR-001"}]}
    assert route_next(with_rules) == "treatment_agent"

    with_treat = {**with_rules, "treatment": {"option": "reminder"}}
    assert route_next(with_treat) == "outreach_agent"

    with_draft_no_approval = {
        **with_treat,
        "outreach_draft": {"body": "hi"},
        "requires_approval": False,
        "approval_status": "n/a",
    }
    assert route_next(with_draft_no_approval) == "output_guard"

    with_draft_needs_approval = {
        **with_treat,
        "outreach_draft": {"body": "hi"},
        "requires_approval": True,
        "approval_status": "pending",
    }
    assert route_next(with_draft_needs_approval) == "approval_gate"

    with_draft_approved = {**with_draft_needs_approval, "approval_status": "approved"}
    assert route_next(with_draft_approved) == "output_guard"


def test_routing_step_count_guard():
    assert (
        route_next({"intent": "collections_action", "step_count": settings.max_graph_steps})
        == "clarify_or_escalate"
    )
