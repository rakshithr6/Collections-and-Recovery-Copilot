"""Typed LangGraph state and Pydantic schemas for node boundaries."""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class IntentResult(BaseModel):
    intent: Literal[
        "collections_action",
        "memory_recall",
        "cross_customer_request",
        "prompt_injection",
        "ambiguous",
        "out_of_scope",
    ]
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class SupervisorDecision(BaseModel):
    next: Literal[
        "segmentation_agent",
        "conduct_retrieval_agent",
        "treatment_agent",
        "outreach_agent",
        "approval_gate",
        "clarify_or_escalate",
        "output_guard",
    ]
    reason: str


class SegmentResult(BaseModel):
    risk_tier: Literal["low", "medium", "high", "critical"]
    hardship_status: Literal["none", "suspected", "confirmed"]
    vulnerable: bool = False
    rationale: str


class BlockedOption(BaseModel):
    option: Literal["reminder", "plan", "settlement", "escalate"]
    rule_id: str
    reason: str


class TreatmentDecision(BaseModel):
    option: Literal["reminder", "plan", "settlement", "escalate"]
    rationale: str
    cited_rule_ids: list[str] = Field(default_factory=list)
    blocked_options: list[BlockedOption] = Field(default_factory=list)
    estimated_amount: float = 0.0


class OutreachDraft(BaseModel):
    channel: Literal["email", "sms", "phone_script", "escalate_internal"]
    subject: str
    body: str
    treatment: Literal["reminder", "plan", "settlement", "escalate"]


class CopilotState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    account_id: str
    account_view: dict[str, Any]
    payment_history: dict[str, Any]
    contact_eligibility: dict[str, Any]
    intent: str
    intent_confidence: float
    segment: dict[str, Any]
    retrieved_rules: list[dict[str, Any]]
    treatment: dict[str, Any]
    outreach_draft: dict[str, Any]
    requires_approval: bool
    approval_status: Literal["pending", "approved", "rejected", "n/a"]
    quarantined_text: str
    scratchpad: dict[str, Any]
    long_term_facts: list[dict[str, Any]]
    guard_blocked: bool
    guard_reason: str
    guardrail_flags: list[str]
    step_count: int
    errors: list[str]
    next: str
    session_id: str
    run_id: str
    final_response: str
