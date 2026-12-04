"""Outreach drafting agent respecting channel consent and prohibited-language rules."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm
from src.state import CopilotState, OutreachDraft


async def outreach_node(state: CopilotState) -> dict:
    """Draft non-coercive customer outreach (or internal escalation summary) for human review."""
    account_view = state.get("account_view", {})
    treatment = state.get("treatment", {})
    consent = account_view.get("consent_flags", {})
    option = treatment.get("option", "reminder")

    llm = get_llm().with_structured_output(OutreachDraft)
    prompt = [
        SystemMessage(
            content=(
                "Draft a compliant, empathetic banking collections outreach for human review (never auto-sent). "
                "Follow CR-007: no threats, no harassment, no misrepresentation. "
                "Never include unmasked account numbers, phone numbers, or emails. "
                "If treatment is 'escalate', set channel='escalate_internal' and draft an internal specialist handoff."
            )
        ),
        HumanMessage(
            content=(
                f"Account (masked): {json.dumps(account_view)}\n"
                f"Preferred channel: {consent.get('preferred_channel', 'email')}\n"
                f"Treatment: {json.dumps(treatment)}"
            )
        ),
    ]
    draft: OutreachDraft = await llm.ainvoke(prompt)
    return {"outreach_draft": draft.model_dump()}
