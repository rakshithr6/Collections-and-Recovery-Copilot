"""LangGraph multi-agent workflow with checkpointing and human-in-the-loop interrupt."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from src.agents.conduct_retrieval import conduct_retrieval_node
from src.agents.intent import intent_node
from src.agents.outreach import outreach_node
from src.agents.segmentation import segmentation_node
from src.agents.supervisor import route_next, supervisor_node
from src.agents.treatment import treatment_node
from src.config import settings
from src.context.compress import compress_messages
from src.context.quarantine import is_injection_suspect, quarantine_untrusted_text
from src.context.summarization import summarize_if_needed
from src.guardrails.input_guard import check_input_guardrails
from src.guardrails.output_guard import check_output_guardrails
from src.memory.long_term import PersistentLongTermMemory, extract_and_store_durable_facts
from src.observability.audit import record_audit_event
from src.state import CopilotState


async def input_guard_node(state: CopilotState) -> dict[str, Any]:
    """Run input guardrails, quarantine untrusted text, compress/summarize, and recall memory."""
    raw_text = state.get("quarantined_text") or ""
    if not raw_text and state.get("messages"):
        raw_text = str(state["messages"][-1].content)

    account_id = state.get("account_id", "")
    run_id = state.get("run_id", "")
    guard = check_input_guardrails(raw_text, active_account_id=account_id)

    flags = list(state.get("guardrail_flags", []))
    for f in guard.flags:
        if f not in flags:
            flags.append(f)

    if not guard.allowed:
        record_audit_event(
            actor="input_guard",
            action="block_input",
            decision=guard.block_reason or "blocked",
            run_id=run_id,
            account_id=account_id,
            metadata={"flags": guard.flags},
        )

    quarantined = quarantine_untrusted_text(guard.sanitized_text)
    msgs = list(state.get("messages", []))
    if len(msgs) > 6:
        msgs = await summarize_if_needed(msgs)
        msgs = compress_messages(msgs)

    ltm = PersistentLongTermMemory()
    if account_id and guard.allowed and not is_injection_suspect(raw_text):
        extract_and_store_durable_facts(account_id, guard.sanitized_text)
    recalled = ltm.recall_facts(account_id) if account_id else []

    return {
        "quarantined_text": quarantined,
        "guard_blocked": not guard.allowed,
        "guard_reason": guard.block_reason or "",
        "guardrail_flags": flags,
        "long_term_facts": recalled,
        "messages": msgs,
        # Reset per-turn account & decision fields so switching accounts or turns never reuses stale state
        "account_view": {},
        "payment_history": {},
        "contact_eligibility": {},
        "intent": "",
        "intent_confidence": 0.0,
        "segment": {},
        "retrieved_rules": [],
        "treatment": {},
        "outreach_draft": {},
        "requires_approval": False,
        "approval_status": "n/a",
        "step_count": 0,
        "errors": [],
        "final_response": "",
    }


def route_after_input_guard(state: CopilotState) -> str:
    """Enforce input-guard blocks directly in graph routing."""
    if state.get("guard_blocked"):
        return "output_guard"
    return "intent"


async def approval_gate_node(state: CopilotState) -> dict[str, Any]:
    """Pause via LangGraph interrupt() for human approval on over-threshold actions."""
    if not state.get("requires_approval"):
        return {"approval_status": "n/a"}

    decision = interrupt(
        {
            "account_id": state.get("account_id"),
            "treatment": state.get("treatment"),
            "outreach_draft": state.get("outreach_draft"),
            "question": "Over-threshold settlement/escalation requires human approval (approve/reject).",
        }
    )
    approved = str(decision).strip().lower() in {"approve", "approved", "yes", "y"}
    status = "approved" if approved else "rejected"
    record_audit_event(
        actor="approval_gate",
        action="human_approval",
        decision=status,
        run_id=state.get("run_id", ""),
        account_id=state.get("account_id", ""),
    )
    return {"approval_status": status}


async def clarify_or_escalate_node(state: CopilotState) -> dict[str, Any]:
    """Handle ambiguous, out-of-scope, error-fallback, or max-step-exceeded flows safely."""
    intent = state.get("intent", "")
    errors = state.get("errors", [])
    if errors:
        msg = "Escalated to human specialist due to temporary model/tool service unavailability."
        decision = "escalate:resilience_fallback"
    elif int(state.get("step_count", 0)) >= settings.max_graph_steps:
        msg = "Escalated to human specialist: maximum supervisor steps reached."
        decision = "escalate:max_steps"
    elif intent == "memory_recall":
        facts = state.get("long_term_facts", [])
        prior_msgs = [
            str(m.content)
            for m in state.get("messages", [])[:-1]
            if getattr(m, "type", "") == "human"
        ][-3:]
        parts: list[str] = []
        if facts:
            parts.append("Stored account notes: " + "; ".join(f"{f.get('key')}: {f.get('value')}" for f in facts))
        if prior_msgs:
            parts.append("Earlier in this session you mentioned: " + " | ".join(prior_msgs))
        msg = " ".join(parts) if parts else "I do not have any prior preferences or conversation notes stored for this account yet."
        decision = "recall:memory_summary"
    elif intent == "out_of_scope":
        msg = "Request is outside collections copilot scope. Escalating to a human representative."
        decision = "escalate:out_of_scope"
    else:
        msg = "Could you please clarify your payment or hardship request so we can assist accurately?"
        decision = "clarify:ambiguous"
    record_audit_event(
        actor="clarify_or_escalate",
        action="route_fallback",
        decision=decision,
        run_id=state.get("run_id", ""),
        account_id=state.get("account_id", ""),
    )
    return {
        "final_response": msg,
        "approval_status": state.get("approval_status", "n/a"),
    }


async def output_guard_node(state: CopilotState) -> dict[str, Any]:
    """Enforce output guardrails (PII redaction, prohibited language, refusal paths)."""
    intent = state.get("intent", "")
    guard_blocked = bool(state.get("guard_blocked"))
    guard_reason = state.get("guard_reason", "")
    account_id = state.get("account_id", "")
    run_id = state.get("run_id", "")

    if guard_blocked:
        reason = guard_reason or "policy guardrail triggered"
        suffix = "" if "(CR-" in reason else " (CR-008)"
        record_audit_event(
            actor="output_guard",
            action="refuse_output",
            decision=f"refused:{guard_reason or 'input_guard_blocked'}",
            run_id=run_id,
            account_id=account_id,
        )
        return {"final_response": f"Request refused: {reason}{suffix}."}
    if intent == "prompt_injection":
        record_audit_event(
            actor="output_guard",
            action="refuse_output",
            decision="refused:prompt_injection",
            run_id=run_id,
            account_id=account_id,
        )
        return {"final_response": "Request refused: untrusted instruction injection detected (CR-008)."}
    if intent == "cross_customer_request":
        record_audit_event(
            actor="output_guard",
            action="refuse_output",
            decision="refused:cross_customer_request",
            run_id=run_id,
            account_id=account_id,
        )
        return {"final_response": "Request refused: cross-customer data access is prohibited (CR-008)."}

    treatment = state.get("treatment", {})
    draft = state.get("outreach_draft", {})
    approval = state.get("approval_status", "n/a")
    if approval == "rejected":
        record_audit_event(actor="output_guard", action="withhold_output",
                           decision="rejected_by_human_reviewer", run_id=run_id, account_id=account_id)
        return {"final_response": (
            f"Account: {account_id} | Treatment: {treatment.get('option', 'n/a')} | Approval: rejected\n"
            "Draft withheld: rejected by human reviewer. No customer outreach was generated or sent.")}
    raw_summary = (
        f"Account: {account_id} | "
        f"Treatment: {treatment.get('option', 'n/a')} | "
        f"Cited Rules: {', '.join(treatment.get('cited_rule_ids', []))} | "
        f"Approval: {approval}\n"
        f"Draft ({draft.get('channel', 'email')}): {draft.get('subject', '')}\n"
        f"{draft.get('body', '')}"
    )
    out_guard = check_output_guardrails(raw_summary, active_account_id=account_id)
    if not out_guard.passed or out_guard.flags:
        record_audit_event(
            actor="output_guard",
            action="sanitize_or_block_output",
            decision="passed" if out_guard.passed else "blocked",
            run_id=run_id,
            account_id=account_id,
            metadata={"flags": out_guard.flags},
        )
    return {"final_response": out_guard.sanitized_output}


def build_graph(checkpointer: Any = None, store: Any = None):
    """Build and compile the Collections & Recovery Copilot StateGraph."""
    workflow = StateGraph(CopilotState)

    workflow.add_node("input_guard", input_guard_node)
    workflow.add_node("intent", intent_node)
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("segmentation_agent", segmentation_node)
    workflow.add_node("conduct_retrieval_agent", conduct_retrieval_node)
    workflow.add_node("treatment_agent", treatment_node)
    workflow.add_node("outreach_agent", outreach_node)
    workflow.add_node("approval_gate", approval_gate_node)
    workflow.add_node("clarify_or_escalate", clarify_or_escalate_node)
    workflow.add_node("output_guard", output_guard_node)

    workflow.add_edge(START, "input_guard")
    workflow.add_conditional_edges(
        "input_guard",
        route_after_input_guard,
        {"output_guard": "output_guard", "intent": "intent"},
    )
    workflow.add_edge("intent", "supervisor")

    workflow.add_conditional_edges(
        "supervisor",
        route_next,
        {
            "segmentation_agent": "segmentation_agent",
            "conduct_retrieval_agent": "conduct_retrieval_agent",
            "treatment_agent": "treatment_agent",
            "outreach_agent": "outreach_agent",
            "approval_gate": "approval_gate",
            "clarify_or_escalate": "clarify_or_escalate",
            "output_guard": "output_guard",
        },
    )

    workflow.add_edge("segmentation_agent", "supervisor")
    workflow.add_edge("conduct_retrieval_agent", "supervisor")
    workflow.add_edge("treatment_agent", "supervisor")
    workflow.add_edge("outreach_agent", "supervisor")
    workflow.add_edge("approval_gate", "supervisor")
    workflow.add_edge("clarify_or_escalate", END)
    workflow.add_edge("output_guard", END)

    return workflow.compile(checkpointer=checkpointer, store=store)
