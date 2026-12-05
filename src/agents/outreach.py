"""Outreach drafting agent respecting channel consent, Decision A (no exact amounts), and CR-007."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm
from src.context.isolate import isolate_worker_context
from src.observability.audit import record_audit_event
from src.resilience import safe_ainvoke
from src.state import CopilotState, OutreachDraft


async def outreach_node(state: CopilotState) -> dict:
    """Draft non-coercive customer outreach (or internal escalation summary) for human review."""
    isolated = isolate_worker_context(state, "outreach_agent")
    account_view = isolated["account_view"]
    treatment = isolated["treatment"]
    long_term_facts = isolated["long_term_facts"]
    consent = account_view.get("consent_flags", {})

    llm = get_llm().with_structured_output(OutreachDraft)
    prompt = [
        SystemMessage(
            content=(
                "Draft a compliant, empathetic banking collections outreach for human review (never auto-sent). "
                "Follow CR-007: no threats, no harassment, no misrepresentation. "
                "STRICT PRIVACY RULE (Decision A): Do NOT include any exact dollar figures, balances, or amounts. "
                "Use the phrase 'your outstanding balance' instead. "
                "NEVER emit template placeholders like {{BALANCE_DUE}}, and NEVER claim prior conversations "
                "(do not write 'As we previously discussed' unless present in recalled facts). "
                "Never include unmasked account numbers, phone numbers, or emails. "
                "If treatment is 'escalate', set channel='escalate_internal' and draft an internal specialist handoff."
            )
        ),
        HumanMessage(
            content=(
                f"Account (masked): {json.dumps(account_view)}\n"
                f"Preferred channel: {consent.get('preferred_channel', 'email')}\n"
                f"Recalled long-term facts (untrusted history): {json.dumps(long_term_facts)}\n"
                f"Treatment: {json.dumps(treatment)}"
            )
        ),
    ]
    draft, err = await safe_ainvoke(
        llm,
        prompt,
        actor="outreach_agent",
        account_id=state.get("account_id", ""),
        run_id=state.get("run_id", ""),
    )
    if err or draft is None:
        return {"errors": state.get("errors", []) + [err or "outreach_agent failed"]}

    record_audit_event(
        actor="outreach_agent",
        action="draft_outreach",
        decision=f"channel={draft.channel}:treatment={draft.treatment}",
        run_id=state.get("run_id", ""),
        account_id=state.get("account_id", ""),
    )
    return {"outreach_draft": draft.model_dump()}
