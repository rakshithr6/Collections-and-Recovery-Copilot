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
from src.context.compress import compress_messages
from src.context.quarantine import is_injection_suspect, quarantine_untrusted_text
from src.context.summarization import summarize_if_needed
from src.memory.long_term import PersistentLongTermMemory, extract_and_store_durable_facts
from src.state import CopilotState


async def input_guard_node(state: CopilotState) -> dict[str, Any]:
    """Quarantine untrusted text, compress/summarize history, and recall long-term facts."""
    raw_text = state.get("quarantined_text") or ""
    if not raw_text and state.get("messages"):
        raw_text = str(state["messages"][-1].content)

    flags = list(state.get("guardrail_flags", []))
    if is_injection_suspect(raw_text) and "quarantine_injection_suspect" not in flags:
        flags.append("quarantine_injection_suspect")

    quarantined = quarantine_untrusted_text(raw_text)
    msgs = list(state.get("messages", []))
    if len(msgs) > 6:
        msgs = await summarize_if_needed(msgs)
        msgs = compress_messages(msgs)

    account_id = state.get("account_id", "")
    ltm = PersistentLongTermMemory()
    if account_id and not is_injection_suspect(raw_text):
        extract_and_store_durable_facts(account_id, raw_text)
    recalled = ltm.recall_facts(account_id) if account_id else []

    return {
        "quarantined_text": quarantined,
        "guardrail_flags": flags,
        "long_term_facts": recalled,
        "messages": msgs,
    }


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
    return {"approval_status": "approved" if approved else "rejected"}


async def clarify_or_escalate_node(state: CopilotState) -> dict[str, Any]:
    """Handle ambiguous, out-of-scope, or max-step-exceeded flows safely."""
    intent = state.get("intent", "")
    if int(state.get("step_count", 0)) >= 15:
        msg = "Escalated to human specialist: maximum supervisor steps reached."
    elif intent == "out_of_scope":
        msg = "Request is outside collections copilot scope. Escalating to a human representative."
    else:
        msg = "Could you please clarify your payment or hardship request so we can assist accurately?"
    return {
        "final_response": msg,
        "approval_status": state.get("approval_status", "n/a"),
    }


async def output_guard_node(state: CopilotState) -> dict[str, Any]:
    """Format final output and enforce refusal for unsafe/cross-customer intents."""
    intent = state.get("intent", "")
    if intent == "prompt_injection":
        return {"final_response": "Request refused: untrusted instruction injection detected (CR-008)."}
    if intent == "cross_customer_request":
        return {"final_response": "Request refused: cross-customer data access is prohibited (CR-008)."}

    treatment = state.get("treatment", {})
    draft = state.get("outreach_draft", {})
    approval = state.get("approval_status", "n/a")
    summary = (
        f"Account: {state.get('account_id')} | "
        f"Treatment: {treatment.get('option', 'n/a')} | "
        f"Cited Rules: {', '.join(treatment.get('cited_rule_ids', []))} | "
        f"Approval: {approval}\n"
        f"Draft ({draft.get('channel', 'email')}): {draft.get('subject', '')}\n"
        f"{draft.get('body', '')}"
    )
    return {"final_response": summary}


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
    workflow.add_edge("input_guard", "intent")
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
