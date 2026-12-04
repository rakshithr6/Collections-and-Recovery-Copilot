"""Treatment selection agent with deterministic Python policy-veto enforcement."""

from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm, settings
from src.context.isolate import isolate_worker_context
from src.context.select import select_relevant_rules
from src.observability.audit import record_audit_event
from src.state import BlockedOption, CopilotState, TreatmentDecision


def apply_policy_veto(
    decision: TreatmentDecision,
    account_view: dict[str, Any],
    segment: dict[str, Any],
    eligibility: dict[str, Any],
) -> tuple[TreatmentDecision, bool]:
    """Deterministically enforce hard conduct rules after LLM proposal.

    Returns (enforced_decision, requires_approval).
    """
    blocked: list[BlockedOption] = list(decision.blocked_options)
    blocked_map = {b.option: b for b in blocked}
    cited = set(decision.cited_rule_ids)
    option = decision.option

    def _block(opt: str, rule_id: str, reason: str) -> None:
        if opt not in blocked_map:
            item = BlockedOption(option=opt, rule_id=rule_id, reason=reason)
            blocked.append(item)
            blocked_map[opt] = item
        cited.add(rule_id)

    # CR-006: Vulnerable customers cannot receive automated reminders or settlements
    if segment.get("vulnerable") or account_view.get("vulnerable_indicator"):
        _block("reminder", "CR-006", "Automated reminder blocked for vulnerable customer")
        _block("settlement", "CR-006", "Automated settlement blocked for vulnerable customer")
        if option in {"reminder", "settlement"}:
            option = "escalate"

    # CR-001 / CR-002: Contact frequency, quiet hours, or Do-Not-Call
    if not eligibility.get("outbound_reminder_eligible", True):
        reasons = ", ".join(eligibility.get("blocking_reasons", ["CR-001:contact_limit"]))
        _block("reminder", "CR-001", f"Outbound reminder blocked ({reasons})")
        if option == "reminder":
            option = "escalate" if eligibility.get("do_not_call") else "plan"

    if eligibility.get("do_not_call"):
        cited.add("CR-002")

    # CR-003: Confirmed hardship should not jump straight to settlement without plan
    if segment.get("hardship_status") == "confirmed" and option == "settlement":
        _block("settlement", "CR-003", "Confirmed hardship requires hardship plan evaluation first")
        option = "plan"

    # CR-004 / CR-005: Approval threshold check
    balance_due = float(account_view.get("balance_due", 0.0))
    requires_approval = False
    if option in {"settlement", "escalate"} and balance_due > settings.settlement_approval_threshold:
        requires_approval = True
        cited.add("CR-004")

    enforced = TreatmentDecision(
        option=option,
        rationale=decision.rationale,
        cited_rule_ids=sorted(cited),
        blocked_options=blocked,
        estimated_amount=balance_due,
    )
    return enforced, requires_approval


async def treatment_node(state: CopilotState) -> dict:
    """Propose compliant treatment via LLM, then apply deterministic policy veto."""
    isolated = isolate_worker_context(state, "treatment_agent")
    account_view = isolated["account_view"]
    segment = isolated["segment"]
    elig = isolated["contact_eligibility"]
    rules = select_relevant_rules(isolated["retrieved_rules"], max_rules=4)

    llm = get_llm().with_structured_output(TreatmentDecision)
    prompt = [
        SystemMessage(
            content=(
                "You are a collections treatment decision agent. Choose one option: "
                "reminder, plan, settlement, or escalate. Cite applicable rule_ids from retrieved_rules "
                "and list any blocked_options with rule_id and reason."
            )
        ),
        HumanMessage(
            content=(
                f"Account: {json.dumps(account_view)}\n"
                f"Segment: {json.dumps(segment)}\n"
                f"Contact eligibility: {json.dumps(elig)}\n"
                f"Retrieved rules: {json.dumps(rules)}"
            )
        ),
    ]
    proposed: TreatmentDecision = await llm.ainvoke(prompt)
    if settings.enable_deterministic_veto:
        final_decision, requires_approval = apply_policy_veto(
            proposed, account_view, segment, elig
        )
    else:
        final_decision = proposed
        requires_approval = (
            proposed.option == "settlement"
            and float(account_view.get("balance_due", 0.0)) > settings.settlement_approval_threshold
        )

    record_audit_event(
        actor="treatment_agent",
        action="select_treatment",
        decision=f"{final_decision.option}:requires_approval={requires_approval}",
        run_id=state.get("run_id", ""),
        account_id=state.get("account_id", ""),
        metadata={
            "cited_rule_ids": final_decision.cited_rule_ids,
            "blocked_options": [b.model_dump() for b in final_decision.blocked_options],
        },
    )

    return {
        "treatment": final_decision.model_dump(),
        "requires_approval": requires_approval,
        "approval_status": "pending" if requires_approval else "n/a",
    }
