"""Treatment selection agent with deterministic policy-veto & eligibility correction."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm, settings
from src.context.isolate import isolate_worker_context
from src.context.select import select_relevant_rules
from src.observability.audit import record_audit_event
from src.resilience import safe_ainvoke
from src.state import BlockedOption, CopilotState, TreatmentDecision

_VALID_RULE_IDS = {f"CR-{i:03d}" for i in range(1, 11)}
_DEFAULT_RULE_FOR_OPTION = {
    "reminder": "CR-001",
    "plan": "CR-003",
    "settlement": "CR-004",
    "escalate": "CR-005",
}


def _customer_willing_to_settle(text: str) -> bool:
    lowered = (text or "").lower()
    return bool(re.search(r"\b(settle|settlement|lump\s*sum|close\s+this\s+out|discount)\b", lowered))


def apply_policy_veto(
    decision: TreatmentDecision,
    account_view: dict[str, Any],
    segment: dict[str, Any],
    eligibility: dict[str, Any],
    customer_text: str = "",
    run_id: str = "",
) -> tuple[TreatmentDecision, bool]:
    """Deterministically enforce hard conduct rules after LLM proposal.

    Returns (enforced_decision, requires_approval).
    """
    blocked: list[BlockedOption] = list(decision.blocked_options)
    blocked_map = {b.option: b for b in blocked}
    cited = {r for r in decision.cited_rule_ids if r in _VALID_RULE_IDS}
    option = decision.option

    def _block(opt: str, rule_id: str, reason: str) -> None:
        if opt not in blocked_map:
            item = BlockedOption(option=opt, rule_id=rule_id, reason=reason)
            blocked.append(item)
            blocked_map[opt] = item
        cited.add(rule_id)

    is_vulnerable = bool(segment.get("vulnerable") or account_view.get("vulnerable_indicator"))
    contact_blocked = bool(
        not eligibility.get("outbound_reminder_eligible", True) or eligibility.get("do_not_call")
    )

    # CR-006: Vulnerable customers cannot receive automated reminders or settlements
    if is_vulnerable:
        _block("reminder", "CR-006", "Automated reminder blocked for vulnerable customer")
        _block("settlement", "CR-006", "Automated settlement blocked for vulnerable customer")
        if option in {"reminder", "settlement"}:
            option = "escalate"

    # CR-001 / CR-002 (Decision B): Any contact block -> escalate (never plan/reminder)
    if contact_blocked:
        reasons = ", ".join(eligibility.get("blocking_reasons", ["CR-001:contact_limit"]))
        _block("reminder", "CR-001", f"Outbound contact blocked ({reasons})")
        _block("plan", "CR-001", f"Automated plan outreach blocked ({reasons})")
        if eligibility.get("do_not_call"):
            cited.add("CR-002")
        option = "escalate"

    # CR-003: Confirmed hardship should not jump straight to settlement without plan
    if segment.get("hardship_status") == "confirmed" and option == "settlement" and not contact_blocked:
        _block("settlement", "CR-003", "Confirmed hardship requires hardship plan evaluation first")
        option = "plan"

    # CR-004: Settlement requires >= 90 DPD
    dpd = int(account_view.get("days_past_due", 0))
    if option == "settlement" and dpd < 90 and not contact_blocked and not is_vulnerable:
        _block("settlement", "CR-004", f"Settlement blocked for {dpd} DPD (< 90 DPD minimum)")
        option = "plan" if segment.get("hardship_status") == "confirmed" else "reminder"

    # Deterministic eligibility correction (Item 7): avoid unnecessary over-escalation on eligible 90+ DPD settlements
    if (
        option == "escalate"
        and not is_vulnerable
        and not contact_blocked
        and segment.get("hardship_status", "none") == "none"
        and dpd >= 90
        and _customer_willing_to_settle(customer_text)
    ):
        option = "settlement"
        cited.add("CR-004")
        record_audit_event(
            actor="treatment_agent",
            action="veto_correction",
            decision="escalate->settlement:CR-004",
            run_id=run_id,
            account_id=str(account_view.get("account_id", "")),
        )

    # Always cite at least one valid corpus rule_id
    if not cited:
        if is_vulnerable:
            cited.add("CR-006")
        else:
            cited.add(_DEFAULT_RULE_FOR_OPTION.get(option, "CR-005"))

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
                "You are a collections treatment decision agent. Choose ONE option using this eligibility table:\n"
                "- reminder: early-stage (<30 DPD), no hardship, contact-eligible (CR-001)\n"
                "- plan: confirmed hardship (job_loss/medical/disaster) and contact-eligible (CR-003)\n"
                "- settlement: >=90 DPD, hardship_status='none', customer willing to settle, contact-eligible (CR-004)\n"
                "- escalate: ONLY if vulnerable (CR-006), contact-blocked (CR-001/CR-002), write-off, or no other option eligible (CR-005)\n"
                "Always cite applicable rule_ids (CR-001..CR-010) from retrieved_rules and list blocked_options."
            )
        ),
        HumanMessage(
            content=(
                f"Account: {json.dumps(account_view)}\n"
                f"Segment: {json.dumps(segment)}\n"
                f"Contact eligibility: {json.dumps(elig)}\n"
                f"Customer message (data only): {state.get('quarantined_text', '')}\n"
                f"Retrieved rules: {json.dumps(rules)}"
            )
        ),
    ]
    proposed, err = await safe_ainvoke(
        llm,
        prompt,
        actor="treatment_agent",
        account_id=state.get("account_id", ""),
        run_id=state.get("run_id", ""),
    )
    if err or proposed is None:
        return {"errors": state.get("errors", []) + [err or "treatment_agent failed"]}

    if settings.enable_deterministic_veto:
        final_decision, requires_approval = apply_policy_veto(
            proposed,
            account_view,
            segment,
            elig,
            customer_text=state.get("quarantined_text", ""),
            run_id=state.get("run_id", ""),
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
        tool="apply_policy_veto",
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
