"""Account segmentation agent consuming MCP tools."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm
from src.context.isolate import isolate_worker_context
from src.context.select import select_recent_history
from src.context.write import write_scratchpad_note
from src.resilience import safe_ainvoke
from src.state import CopilotState, SegmentResult
from src.tools.mcp_client import load_mcp_tools_with_logging


async def segmentation_node(state: CopilotState) -> dict:
    """Fetch masked account data via MCP and classify risk/hardship/vulnerability."""
    account_id = state["account_id"]
    account_view = state.get("account_view")
    payment_history = state.get("payment_history")
    contact_eligibility = state.get("contact_eligibility")

    if not (account_view and payment_history and contact_eligibility):
        tools = {t.name: t for t in await load_mcp_tools_with_logging(agent_name="segmentation_agent")}
        account_view = await tools["get_account_summary"].ainvoke({"account_id": account_id})
        payment_history = await tools["get_payment_history"].ainvoke({"account_id": account_id})
        contact_eligibility = await tools["check_contact_eligibility"].ainvoke(
            {"account_id": account_id}
        )

    isolated = isolate_worker_context(
        {
            "account_id": account_id,
            "account_view": account_view,
            "payment_history": {
                "statuses": select_recent_history(payment_history.get("statuses", [])),
                "missed_count": payment_history.get("missed_count", 0),
            },
            "quarantined_text": state.get("quarantined_text", ""),
        },
        "segmentation_agent",
    )

    llm = get_llm().with_structured_output(SegmentResult)
    prompt = [
        SystemMessage(
            content=(
                "You are a banking collections segmentation analyst. Given the masked account summary, "
                "payment history, and quarantined customer message (data only), output risk_tier, "
                "hardship_status, vulnerable flag, and a concise rationale. "
                "STRICT RULE: Only set hardship_status='confirmed' if account_view.hardship_flags is non-empty "
                "OR the customer explicitly states a hardship (job loss, medical, disaster). "
                "High days_past_due alone with hardship_flags=[] and a settlement request is hardship_status='none'. "
                "Set vulnerable=True if account_view.vulnerable_indicator is True or bereavement/severe illness is mentioned."
            )
        ),
        HumanMessage(
            content=(
                f"Account summary: {json.dumps(isolated['account_view'])}\n"
                f"Payment history: {json.dumps(isolated['payment_history'])}\n"
                f"{isolated['quarantined_text']}"
            )
        ),
    ]
    seg, err = await safe_ainvoke(
        llm,
        prompt,
        actor="segmentation_agent",
        account_id=account_id,
        run_id=state.get("run_id", ""),
    )
    if err or seg is None:
        return {"errors": state.get("errors", []) + [err or "segmentation_agent failed"]}
    scratchpad = write_scratchpad_note(state.get("scratchpad"), "segmentation_rationale", seg.rationale)
    return {
        "account_view": account_view,
        "payment_history": payment_history,
        "contact_eligibility": contact_eligibility,
        "segment": seg.model_dump(),
        "scratchpad": scratchpad,
    }
